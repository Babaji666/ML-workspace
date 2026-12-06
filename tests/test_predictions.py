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
        for historical in originals:
            endpoint = f"/api/v1/runs/{historical['id']}/predictions"
            assert client.http.get(endpoint).json()["available"] is False
            assert client.http.get(endpoint + "/0").status_code == 404
        paired = "/api/v1/comparisons/predictions"
        historical_pair = {
            "left": parent["id"],
            "right": next(r["id"] for r in originals if r["id"] != parent["id"]),
        }
        assert client.http.get(paired, params=historical_pair).json()["state"] == "unavailable"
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


def test_explorer_verified_pages_matrix_and_detail(wine):
    import csv
    import io

    client, run, _ = wine
    path = f"/api/v1/runs/{run['id']}/predictions"
    record = json.loads(client.artifact_bytes(run["id"], PREDICTIONS_ARTIFACT))
    split = json.loads(client.artifact_bytes(run["id"], "split.json"))
    rows = record["rows"]
    response = client.http.get(path, params={"limit": 2})
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == page["summary"]["row_count"] == len(rows)
    assert [row["row_index"] for row in page["items"]] == split["validation"][:2]
    assert (
        client.http.get(path + "?limit=2&offset=2").json()["items"][0]["row_index"]
        == split["validation"][2]
    )
    correct = client.http.get(path + "?outcome=correct&limit=100").json()
    assert [item["row_index"] for item in correct["items"]] == [
        row["row_index"] for row in rows if row["observed"] == row["predicted"]
    ]
    matrix = page["summary"]["matrix"]
    for i, actual in enumerate(record["labels"]):
        for j, predicted in enumerate(record["labels"]):
            matches = [r for r in rows if (r["observed"], r["predicted"]) == (actual, predicted)]
            assert matrix[i][j] == len(matches)
            result = client.http.get(
                path, params={"actual": actual, "predicted": predicted, "outcome": "incorrect"}
            ).json()
            assert result["total"] == (len(matches) if actual != predicted else 0)
    assert page["summary"]["accuracy"] == pytest.approx(run["metrics"]["validation_accuracy"])
    assert page["summary"]["macro_f1"] == pytest.approx(run["metrics"]["validation_f1_macro"])
    row = rows[0]
    detail = client.http.get(f"{path}/{row['row_index']}").json()
    table = list(
        csv.DictReader(io.StringIO(client.dataset_bytes(run["dataset_version_id"]).decode()))
    )
    values = table[row["row_index"]]
    values.pop(record["target"])
    assert detail["features"] == values
    assert detail["probabilities"] == row["probabilities"]
    assert detail["reference"] == page["items"][0]["reference"]
    assert (
        next(a["digest"] for a in run["artifacts"] if a["name"] == PREDICTIONS_ARTIFACT)
        in detail["reference"]
    )
    assert client.http.get(path + "?offset=1000").json()["items"] == []
    for suffix in ("/-1", "/foo", "?limit=101", "?offset=-1", "?actual=999", "?outcome=no"):
        assert client.http.get(path + suffix).status_code == 422
    for index in [*split["train"][:1], *split["test"][:1], 9999]:
        assert client.http.get(f"{path}/{index}").status_code == 404
    assert client.http.post(path, headers={"Origin": "https://external.invalid"}).status_code == 403


@pytest.mark.parametrize(
    "damage", ["missing", "corrupt", "oversized", "malformed", "dataset_binding", "missing_row"]
)
def test_explorer_refuses_damaged_evidence(wine, tmp_path, damage):
    client, run, _ = wine
    artifact = next(a for a in run["artifacts"] if a["name"] == PREDICTIONS_ARTIFACT)
    digest = artifact["digest"]
    root = tmp_path / "workspace"
    blob = root / "blobs" / digest[:2] / digest
    if damage == "missing":
        blob.unlink()
    elif damage == "corrupt":
        blob.write_bytes(b"corrupt")
    else:
        record = json.loads(blob.read_bytes())
        if damage == "dataset_binding":
            record["dataset_version_id"] = "foreign"
        if damage == "missing_row":
            record["rows"].pop()
        contents = {"malformed": b"{", "oversized": b" " * (1024**2 + 1)}.get(
            damage, json.dumps(record).encode()
        )
        replacement = hashlib.sha256(contents).hexdigest()
        path = root / "blobs" / replacement[:2] / replacement
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(contents)
        with sqlite3.connect(root / "metadata.sqlite3") as db:
            db.execute("INSERT INTO blobs VALUES (?,?)", (replacement, len(contents)))
            db.execute(
                "UPDATE artifacts SET digest=? WHERE run_id=? AND name=?",
                (replacement, run["id"], PREDICTIONS_ARTIFACT),
            )
    for suffix in ("", "/0"):
        response = client.http.get(f"/api/v1/runs/{run['id']}/predictions{suffix}")
        assert response.status_code == (500 if damage in {"missing", "corrupt"} else 422)
        pair_ids = {
            "left": run["id"],
            "right": next(
                item["id"] for item in client.list_runs()["items"] if item["id"] != run["id"]
            ),
        }
        paired = client.http.get("/api/v1/comparisons/predictions" + suffix, params=pair_ids)
        assert paired.status_code == response.status_code
        assert "items" not in paired.json()
        assert "items" not in response.json()


def test_explorer_undefined_class_statistics():
    from ml_workspace.prediction_explorer import class_statistics

    classes = class_statistics([0, 1, 2], [[2, 0, 0], [1, 0, 0], [0, 0, 0]])
    assert classes[0]["precision"] == pytest.approx(2 / 3)
    assert classes[1] == {"label": 1, "precision": None, "recall": 0.0, "f1": 0.0, "support": 1}
    assert classes[2] == {"label": 2, "precision": None, "recall": None, "f1": None, "support": 0}


def test_explorer_limits_before_aggregating(wine):
    client, run, _ = wine
    with pytest.raises(InvalidInput, match="at most 2 recorded classes"):
        read_validation_predictions(
            run,
            client.artifact_bytes,
            client.dataset_bytes(run["dataset_version_id"]),
            max_classes=2,
        )


@pytest.mark.parametrize("name", ["validation_accuracy", "validation_f1_macro"])
def test_explorer_rejects_metric_drift_before_serving_rows(wine, tmp_path, name):
    client, run, _ = wine
    with sqlite3.connect(tmp_path / "workspace" / "metadata.sqlite3") as db:
        db.execute(
            "UPDATE metrics SET value = 0.25 WHERE run_id = ? AND name = ?", (run["id"], name)
        )
    endpoint = f"/api/v1/runs/{run['id']}/predictions"
    for suffix in ("", "/0"):
        response = client.http.get(endpoint + suffix)
        assert response.status_code == 422
        assert name in response.json()["detail"]


def test_explorer_requires_completed_evaluation(wine):
    client, parent, _ = wine
    run = client.create_run(parent["dataset_version_id"], "unfinished")
    endpoint = f"/api/v1/runs/{run['id']}/predictions"
    for _ in range(2):
        assert client.http.get(endpoint).json() == {
            "available": False,
            "reason": "Prediction inspection requires a completed run.",
        }
        assert client.http.get(endpoint + "/10").status_code == 404
        if client.get_run(run["id"])["status"] == "RUNNING":
            client.finish_run(run["id"], status="FAILED", error_message="fixture")


def test_wine_disagreement_pair(wine):
    client, tree, _ = wine
    left = next(r["id"] for r in client.list_runs()["items"] if r["id"] != tree["id"])
    params = {"left": left, "right": tree["id"]}
    path = "/api/v1/comparisons/predictions"
    page = client.http.get(path, params=params)
    assert page.status_code == 200
    assert page.json()["summary"] == dict(
        validation_rows=36,
        different_predicted_labels=3,
        different_correctness=3,
        both_correct=33,
        left_only_correct=3,
        right_only_correct=0,
        both_incorrect=0,
    )
    assert [r["row_index"] for r in page.json()["items"]] == [25, 65, 71]
    detail = client.http.get(path + "/25", params=params).json()
    assert detail["features"]["alcohol"] == "13.05"
    assert detail["probabilities"][1] == {
        "label": 1,
        "left": detail["probabilities"][1]["left"],
        "right": 1,
    }
    swapped = client.http.get(path, params={"left": tree["id"], "right": left}).json()
    assert swapped["summary"]["right_only_correct"] == 3
    assert swapped["items"][0]["left"] == detail["right"]
    assert (
        client.http.get(path, params={**params, "limit": 1, "offset": 1}).json()["items"][0][
            "row_index"
        ]
        == 65
    )
    assert client.http.get(path, params={**params, "right": left}).status_code == 422
    from concurrent.futures import ThreadPoolExecutor

    forward = {**params, "outcome": "left_only_correct"}
    reverse = {"left": tree["id"], "right": left, "outcome": "left_only_correct"}
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda query: client.http.get(path, params=query).json(), [forward, reverse] * 4
            )
        )
    assert [result["total"] for result in results] == [3, 0] * 4
    for suffix in ("/-1", "/no"):
        assert client.http.get(path + suffix, params=params).status_code == 422
    split = json.loads(client.artifact_bytes(tree["id"], "split.json"))
    for idx in (split["test"][0], split["train"][0]):
        assert client.http.get(f"{path}/{idx}", params=params).status_code == 404
    assert (
        client.http.post(
            path, params=params, headers={"Origin": "https://example.invalid"}
        ).status_code
        == 403
    )
    assert client.http.get(path + "/999", params=params).status_code == 404


def test_pair_bounds_and_scientific_cases(wine, tmp_path):
    import time
    import tracemalloc

    from sklearn.metrics import f1_score

    from ml_workspace.comparison import METRICS
    from ml_workspace.disagreements import paired_predictions, probability_map
    from ml_workspace.service import WorkspaceService

    client, tree, _ = wine
    service = WorkspaceService(Workspace.open(tmp_path / "workspace"))
    runs = [client.get_run(r["id"]) for r in client.list_runs()["items"]]
    ids = [r["id"] for r in runs]
    # Build disposable, independently bound records using the same real blob store.
    from io import BytesIO

    def blob(raw):
        digest, size = service.store.put(BytesIO(raw))
        return {"digest": digest, "size_bytes": size}

    snapshot = client.dataset_bytes(tree["dataset_version_id"]).splitlines()
    padding = b"0" * ((8 * 1024**2 - sum(map(len, snapshot)) - 500) // 178)
    dataset = blob(b"\n".join([snapshot[0], *(padding + line for line in snapshot[1:])]) + b"\n")
    for side, run in enumerate(runs):
        entries = {a["name"]: a for a in run["artifacts"]}

        def read(name):
            return json.loads(client.artifact_bytes(run["id"], name))

        manifest, split, record = map(read, ["manifest.json", "split.json", PREDICTIONS_ARTIFACT])
        run["dataset_version"] = {**run["dataset_version"], **dataset}
        for value in [manifest, split, record]:
            value["dataset_digest"] = dataset["digest"]
        manifest["evaluation"]["labels"] = record["labels"] = list(range(64))
        for name, value in [("manifest.json", manifest), ("split.json", split)]:
            entries[name].update(blob(json.dumps(value).encode()))
            record["artifact_digests"][name] = entries[name]["digest"]
        rows = record["rows"]
        # Swap which of two same-class rows is wrong; a third row is wrong on both sides.
        same = [r for r in rows if r["observed"] == 0]
        for r in rows:
            r.update(predicted=r["observed"], probabilities=None)
        same[side]["predicted"] = 1
        same[2]["predicted"] = 1 + side
        # Equal aggregates require equal per-class FP counts across predictors too.
        same[3]["predicted"] = 2 - side
        actual = [r["observed"] for r in rows]
        predicted = [r["predicted"] for r in rows]
        run["metrics"] = dict(
            zip(
                METRICS,
                [
                    sum(x == y for x, y in zip(actual, predicted)) / len(rows),
                    f1_score(
                        actual, predicted, labels=list(range(64)), average="macro", zero_division=0
                    ),
                ],
                strict=True,
            )
        )
        entries[PREDICTIONS_ARTIFACT].update(blob(json.dumps(record).encode().ljust(1024**2)))
    assert runs[0]["metrics"] == runs[1]["metrics"]
    from unittest.mock import patch

    with patch.object(service, "run", side_effect=lambda key: runs[ids.index(key)]):
        tracemalloc.start()
        try:
            start = time.perf_counter()
            page = paired_predictions(service, *ids)
            elapsed = time.perf_counter() - start
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        print(f"Near limits: snapshot={dataset['size_bytes']} bytes, peak={peak}, {elapsed:.3f}s")
        assert peak < 160 * 1024**2 and elapsed < 15
        assert page["total"] == 4 and page["summary"]["different_correctness"] == 2
        assert page["summary"]["both_incorrect"] == 2
        assert probability_map([7, 2], [0.8, 0.2]) == {7: 0.8, 2: 0.2}
        with pytest.raises(InvalidInput):
            probability_map([7, 7], [0.5, 0.5])


def test_pair_availability_and_read_budget(wine, tmp_path, monkeypatch):
    from collections import Counter

    from ml_workspace import disagreements

    client, parent, _ = wine
    child = client.rerun(parent["id"])["run_id"]
    other = next(
        r["id"] for r in client.list_runs()["items"] if r["id"] not in (child, parent["id"])
    )
    counts = Counter()
    read = disagreements._verified_bytes

    def counted(service, entry, cap):
        counts[entry["digest"]] += 1
        return read(service, entry, cap)

    monkeypatch.setattr(disagreements, "_verified_bytes", counted)
    api = "/api/v1/comparisons/predictions"
    pair = {"left": parent["id"], "right": child}
    page = client.http.get(api, params=pair).json()
    assert page["state"] == "available" and page["total"] == 0
    assert page["summary"]["validation_rows"] == 36
    assert max(counts.values()) == 1
    assert counts[parent["dataset_version"]["digest"]] == 1
    assert client.http.get(api, params={**pair, "limit": 101}).status_code == 422
    # Make a protocol mismatch on a disposable copy of the saved split.
    split = json.loads(client.artifact_bytes(child, "split.json"))
    split["validation"].reverse()
    raw = json.dumps(split).encode()
    digest = hashlib.sha256(raw).hexdigest()
    root = tmp_path / "workspace"
    path = root / "blobs" / digest[:2] / digest
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(raw)
    with sqlite3.connect(root / "metadata.sqlite3") as db:
        db.execute("INSERT INTO blobs VALUES (?,?)", (digest, len(raw)))
        db.execute(
            "UPDATE artifacts SET digest=? WHERE run_id=? AND name='split.json'", (digest, child)
        )
    counts.clear()
    response = client.http.get(api, params=pair).json()
    assert (
        response["state"] == "incompatible" and "Different validation_rows." in response["reasons"]
    )
    assert parent["dataset_version"]["digest"] not in counts
    assert "summary" not in response
    assert (
        client.http.get(api, params={"left": other, "right": parent["id"]}).json()["state"]
        == "available"
    )
