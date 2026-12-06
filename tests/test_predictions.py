"""Prediction evidence validation, lifecycle, and archived workspace compatibility."""

import hashlib
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.errors import InvalidInput
from ml_workspace.predictions import PREDICTIONS_ARTIFACT, read_validation_predictions
from ml_workspace.reproduce import RC6_RERUN_SOURCE, source_digest
from ml_workspace.sdk import Client
from ml_workspace.storage import Workspace


@pytest.fixture
def wine(tmp_path):
    pytest.importorskip("sklearn")
    workspace = Workspace.initialize(tmp_path / "workspace")
    train = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "examples/classification/train.py")
    )["train"]
    with (
        TestClient(create_app(workspace.root)) as http,
        Client(transport=httpx.MockTransport(http.send)) as client,
    ):
        train(client, tmp_path)
        original = client.get_run(client.list_runs()["items"][0]["id"])
        yield client, original, train


@pytest.mark.parametrize(
    "mutate",
    [
        lambda record: record.update(schema_version=2),
        lambda record: record.update(schema_version=True),
        lambda record: record.update(partition="test"),
        lambda record: record.update(run_id="different"),
        lambda record: record.update(target="different"),
        lambda record: record.update(row_count=35),
        lambda record: record["labels"].reverse(),
        lambda record: record["artifact_digests"].update({"model.pkl": "0" * 64}),
        lambda record: record["rows"][0].update(row_index=record["rows"][1]["row_index"]),
        lambda record: record["rows"][0].update(predicted=3),
        lambda record: record["rows"][0].update(observed=(record["rows"][0]["observed"] + 1) % 3),
        lambda record: record["rows"][0].update(probabilities=[0.1, 0.2, 0.3]),
        lambda record: record["rows"][0].update(probabilities=[float("nan"), 0, 1]),
        lambda record: record["rows"][0].update(probabilities=None),
        lambda record: record["rows"][0].update(extra="unexpected"),
    ],
)
def test_rejects_invalid_prediction_evidence(wine, mutate):
    client, run, _ = wine
    data = client.dataset_bytes(run["dataset_version_id"])
    record = json.loads(client.artifact_bytes(run["id"], PREDICTIONS_ARTIFACT))
    mutate(record)

    def read(run_id, name):
        if name == PREDICTIONS_ARTIFACT:
            return json.dumps(record).encode()
        return client.artifact_bytes(run_id, name)

    with pytest.raises(InvalidInput):
        read_validation_predictions(run, read, data)


@pytest.mark.parametrize("metric", ["validation_accuracy", "validation_f1_macro"])
def test_reconciles_each_saved_metric(wine, metric):
    client, run, _ = wine
    data = client.dataset_bytes(run["dataset_version_id"])
    run["metrics"][metric] = 0.125
    with pytest.raises(InvalidInput, match=metric):
        read_validation_predictions(run, client.artifact_bytes, data)


def test_rejects_held_out_row_even_with_matching_metrics(wine):
    client, run, _ = wine
    data = client.dataset_bytes(run["dataset_version_id"])
    split = json.loads(client.artifact_bytes(run["id"], "split.json"))
    record = json.loads(client.artifact_bytes(run["id"], PREDICTIONS_ARTIFACT))
    record["rows"][0]["row_index"] = split["test"][0]

    def read(run_id, name):
        if name == PREDICTIONS_ARTIFACT:
            return json.dumps(record).encode()
        return client.artifact_bytes(run_id, name)

    with pytest.raises(InvalidInput, match="saved validation rows"):
        read_validation_predictions(run, read, data)


def test_prediction_upload_failure_marks_original_and_rerun_failed(wine, monkeypatch, tmp_path):
    client, parent, train = wine
    upload = client.log_artifact

    def fail_prediction_upload(run_id, path):
        if path.name == PREDICTIONS_ARTIFACT:
            raise OSError("prediction upload failed")
        return upload(run_id, path)

    monkeypatch.setattr(client, "log_artifact", fail_prediction_upload)
    with pytest.raises(OSError, match="prediction upload failed"):
        train(client, tmp_path)
    with pytest.raises(OSError, match="prediction upload failed"):
        client.rerun(parent["id"])

    failed = client.list_runs(status="FAILED")["items"]
    assert len(failed) == 2
    assert {item["parent_run_id"] for item in failed} == {None, parent["id"]}
    for item in failed:
        run = client.get_run(item["id"])
        assert PREDICTIONS_ARTIFACT not in {entry["name"] for entry in run["artifacts"]}
        with pytest.raises(InvalidInput, match="completed run"):
            read_validation_predictions(run, client.artifact_bytes, b"")


def test_archived_rc6_child_is_eligible_without_rewriting_history(tmp_path, monkeypatch):
    archived = os.getenv("MLW_RC6_WORKSPACE")
    if not archived:
        pytest.skip("Set MLW_RC6_WORKSPACE to the archived rc6 tester workspace.")
    pytest.importorskip("sklearn")
    root = tmp_path / "archived-copy"
    shutil.copytree(archived, root, ignore=shutil.ignore_patterns(".serve.lock"))
    with (
        TestClient(create_app(root)) as http,
        Client(transport=httpx.MockTransport(http.send)) as client,
    ):
        originals = [client.get_run(item["id"]) for item in client.list_runs()["items"]]
        parent = next(item for item in originals if item["parent_run_id"])
        source = client.artifact_bytes(parent["id"], "reproduce.py")
        assert source_digest(source) == RC6_RERUN_SOURCE
        data = client.dataset_bytes(parent["dataset_version_id"])
        with pytest.raises(InvalidInput, match="Missing validation-predictions"):
            read_validation_predictions(parent, client.artifact_bytes, data)
        report = client.rerun(parent["id"])
        assert report["matched"] and set(report["absolute_errors"].values()) == {0.0}
        child = client.get_run(report["run_id"])
        assert child["parent_run_id"] == parent["id"]
        assert read_validation_predictions(child, client.artifact_bytes, data).row_count == 36
        for old in originals:
            assert client.get_run(old["id"]) == old
            for artifact in old["artifacts"]:
                contents = client.artifact_bytes(old["id"], artifact["name"])
                assert hashlib.sha256(contents).hexdigest() == artifact["digest"]
        read = client.artifact_bytes

        def tampered(run_id, name):
            contents = read(run_id, name)
            return contents + b"\n# changed\n" if name == "reproduce.py" else contents

        monkeypatch.setattr(client, "artifact_bytes", tampered)
        with pytest.raises(InvalidInput, match="Training source differs"):
            client.rerun(parent["id"])
        assert client.list_runs()["total"] == len(originals) + 1
    with sqlite3.connect(root / "metadata.sqlite3") as db:
        assert db.execute("PRAGMA user_version").fetchone() == (5,)
    archived_python = os.getenv("MLW_RC6_PYTHON")
    if archived_python:
        # Ignore the development worktree's PYTHONPATH and import the installed rc6 wheel.
        script = """
import sys
from importlib.metadata import version
from pathlib import Path
from fastapi.testclient import TestClient
from ml_workspace.api import create_app
assert version("ml-workspace-local") == "0.2.0rc6"
with TestClient(create_app(Path(sys.argv[1]))) as http:
    for run_id in sys.argv[2:]:
        response = http.get(f"/api/v1/runs/{run_id}")
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "COMPLETED"
"""
        result = subprocess.run(
            [archived_python, "-I", "-c", script, str(root), *(run["id"] for run in originals)],
            capture_output=True,
            text=True,
            timeout=45,
        )
        assert result.returncode == 0, result.stdout + result.stderr
