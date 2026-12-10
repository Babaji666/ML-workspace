"""Numerical model export qualification and immutable-evidence checks."""

import hashlib
import json
import math
import os
import runpy
import shutil
import sqlite3
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.errors import InvalidInput
from ml_workspace.sdk import Client
from ml_workspace.storage import Workspace

EXPORT = "inference-model.v1.json"


@pytest.fixture
def trained(tmp_path, monkeypatch):
    from sklearn.pipeline import Pipeline

    fitted = []
    fit = Pipeline.fit

    def capture(self, features, labels):
        result = fit(self, features, labels)
        fitted.append((self, features.copy()))
        return result

    monkeypatch.setattr(Pipeline, "fit", capture)
    train = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "examples/classification/train.py")
    )["train"]
    workspace = Workspace.initialize(tmp_path / "workspace")
    with (
        TestClient(create_app(workspace.root)) as http,
        Client(transport=httpx.MockTransport(http.send)) as client,
    ):
        train(client, tmp_path)
        runs = {
            run["parameters"]["model"]: run
            for item in client.list_runs()["items"]
            if (run := client.get_run(item["id"]))
        }
        yield client, runs, fitted, train


def test_current_recipe_exports_only_qualified_family(trained):
    client, runs, fitted, _ = trained
    assert len(fitted) == 2
    tree = runs["tree"]
    assert tree["status"] == "COMPLETED"
    assert EXPORT in {artifact["name"] for artifact in tree["artifacts"]}
    assert runs["logistic"]["status"] == "COMPLETED"
    assert EXPORT not in {artifact["name"] for artifact in runs["logistic"]["artifacts"]}
    report = client.rerun(runs["logistic"]["id"])
    assert report["matched"]
    assert set(report["absolute_errors"].values()) == {0.0}
    child = client.get_run(report["run_id"])
    assert EXPORT not in {artifact["name"] for artifact in child["artifacts"]}


@pytest.mark.parametrize("child", [False, True])
def test_tree_parity_on_validation_and_threshold_probes(trained, child):
    import csv
    import io

    import numpy as np

    from ml_workspace.inference_model import evaluate, parse_export

    client, runs, fitted, _ = trained
    run = runs["tree"]
    if child:
        report = client.rerun(run["id"])
        assert report["matched"]
        run = client.get_run(report["run_id"])
    model, training = fitted[-1]
    record = parse_export(client.artifact_bytes(run["id"], EXPORT))
    split = json.loads(client.artifact_bytes(run["id"], "split.json"))
    data = client.dataset_bytes(run["dataset_version_id"])
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))[1:]
    validation = np.asarray([rows[i][:-1] for i in split["validation"]], dtype=float)
    tree = model[-1].tree_
    probes = list(validation)
    leaves = set(model[-1].apply(training))
    assert len(leaves) == tree.n_leaves
    probes.extend(training)
    for node, feature in enumerate(tree.feature):
        if feature < 0:
            continue
        threshold = tree.threshold[node]
        rounded = np.float32(threshold)
        representatives = training[
            model[-1].decision_path(training)[:, node].toarray().ravel() != 0
        ]
        assert len(representatives)
        for value in (
            np.nextafter(rounded, np.float32(-np.inf)),
            rounded,
            np.nextafter(rounded, np.float32(np.inf)),
            threshold,
            np.nextafter(threshold, -np.inf),
            np.nextafter(threshold, np.inf),
        ):
            probe = representatives[0].copy()
            probe[feature] = value
            probes.append(probe)
    probes.extend(
        np.full(13, value)
        for value in (0.0, -0.0, np.finfo(np.float32).max, -np.finfo(np.float32).max)
    )
    raw_binary64_would_diverge = False
    for vector in probes:
        node = 0
        while tree.children_left[node] != -1:
            node = (
                tree.children_left[node]
                if vector[tree.feature[node]] <= tree.threshold[node]
                else tree.children_right[node]
            )
        raw_binary64_would_diverge |= node != model[-1].apply([vector])[0]
        result = evaluate(record, vector.tolist())
        assert result.predicted_class == int(model.predict([vector])[0])
        assert result.probabilities == pytest.approx(
            model.predict_proba([vector])[0].tolist(), abs=1e-12, rel=0
        )
    assert raw_binary64_would_diverge
    for value in (math.inf, math.nan, float(np.finfo(np.float32).max) * 2, True):
        with pytest.raises(InvalidInput):
            evaluate(record, [value, *([0.0] * 12)])


def test_export_upload_failure_preserves_failed_lifecycle(trained, tmp_path, monkeypatch):
    client, runs, _, train = trained
    upload = client.log_artifact

    def fail(run_id, path):
        if path.name == EXPORT:
            raise OSError("numerical export upload failed")
        return upload(run_id, path)

    monkeypatch.setattr(client, "log_artifact", fail)
    with pytest.raises(OSError, match="numerical export upload failed"):
        train(client, tmp_path)
    with pytest.raises(OSError, match="numerical export upload failed"):
        client.rerun(runs["tree"]["id"])
    failed = client.list_runs(status="FAILED")["items"]
    assert {run["parent_run_id"] for run in failed} == {None, runs["tree"]["id"]}
    assert client.get_run(runs["tree"]["id"]) == runs["tree"]


def test_rejects_bad_numeric_state(trained):
    from ml_workspace.inference_model import parse_export

    client, runs, _, _ = trained
    raw = client.artifact_bytes(runs["tree"]["id"], EXPORT)
    assert parse_export(raw)
    for bad in (
        b" " * 65537,
        b'{"schema_version":1,"schema_version":1}',
        b"[[" * 512 + b"0" + b"]]" * 512,
        b'{"value":' + b"1" * 1000 + b"}",
        raw[:-15],
    ):
        with pytest.raises(InvalidInput):
            parse_export(bad)

    def branch(record):
        return next(node for node in record["nodes"] if node["kind"] == "branch")

    def leaf(record):
        return next(node for node in record["nodes"] if node["kind"] == "leaf")

    for change in (
        lambda r: r.update(schema_version=True),
        lambda r: r.update(labels=[0, 1, 1]),
        lambda r: r.update(features=r["features"][:12]),
        lambda r: r.update(extra="unexpected"),
        lambda r: r["training_ranges"][0].update(min=1, max=0),
        lambda r: branch(r).update(left=0),
        lambda r: branch(r).update(right=branch(r)["left"]),
        lambda r: branch(r).update(feature=13),
        lambda r: branch(r).update(threshold=float("inf")),
        lambda r: branch(r).update(threshold=True),
        lambda r: branch(r).update(threshold="1e-2"),
        lambda r: leaf(r).update(probabilities=[0.1, 0.2, 0.3]),
        lambda r: leaf(r).update(probabilities=[0, 2, -1]),
        lambda r: r["nodes"].append(dict(leaf(r))),
    ):
        record = json.loads(raw)
        change(record)
        with pytest.raises(InvalidInput):
            parse_export(json.dumps(record).encode())


def test_loader_checks_stored_bindings_without_opening_pickle(trained, tmp_path, monkeypatch):
    from ml_workspace.inference_model import load_model
    from ml_workspace.service import WorkspaceService

    _, runs, _, _ = trained
    tree, logistic = runs["tree"], runs["logistic"]
    service = WorkspaceService(Workspace.open(tmp_path / "workspace"))
    entry = next(a for a in tree["artifacts"] if a["name"] == EXPORT)
    pickle_entry = next(a for a in tree["artifacts"] if a["name"] == "model.pkl")
    pickle_path = service.store.path(pickle_entry["digest"])
    open_path = Path.open

    def guard(path, *args, **kwargs):
        assert path != pickle_path
        return open_path(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    assert load_model(service, logistic) is None
    loaded = load_model(service, tree)
    assert loaded.reference == f"mlw:run:{tree['id']}:sha256:{entry['digest']}:inference-model:v1"

    assert load_model(service, {**tree, "status": "FAILED"}) is None
    with pytest.raises(InvalidInput):
        load_model(service, {**tree, "id": logistic["id"]})

    for name in (
        "model.pkl",
        "train.py",
        "manifest.json",
        "split.json",
        "validation-predictions.v1.json",
    ):
        run = {
            **tree,
            "artifacts": [
                {**artifact, "digest": "0" * 64} if artifact["name"] == name else artifact
                for artifact in tree["artifacts"]
            ],
        }
        with pytest.raises(InvalidInput):
            load_model(service, run)

    from ml_workspace.errors import IntegrityFailure

    blob = service.store.path(entry["digest"])
    blob.write_bytes(b"damaged")
    with pytest.raises(IntegrityFailure):
        load_model(service, tree)


def test_previous_stage7_worker_remains_eligible():
    from ml_workspace.reproduce import STAGE7_PREDICTIONS_RERUN_SOURCE

    assert STAGE7_PREDICTIONS_RERUN_SOURCE == (
        "6cdb60c74f37a8c8b8d1c04b735c55f99a5d74ee59e6861edb6939f51fb5ebf2"
    )


def test_pre74_archive_original_and_children(tmp_path):
    from ml_workspace.inference_model import load_model
    from ml_workspace.service import WorkspaceService

    archived = os.environ.get("MLW_PRE74_WORKSPACE")
    if not archived:
        pytest.skip("Set MLW_PRE74_WORKSPACE to a workspace recorded by checkpoint 6a79ad7.")
    root = tmp_path / "copy"
    shutil.copytree(archived, root, ignore=shutil.ignore_patterns(".serve.lock"))
    with (
        TestClient(create_app(root)) as http,
        Client(transport=httpx.MockTransport(http.send)) as client,
    ):
        service = WorkspaceService(Workspace.open(root))
        originals = [client.get_run(row["id"]) for row in client.list_runs()["items"]]
        for previous in originals:
            assert load_model(service, previous) is None
            report = client.rerun(previous["id"])
            assert report["matched"] and set(report["absolute_errors"].values()) == {0.0}
            assert client.get_run(previous["id"]) == previous
            for entry in previous["artifacts"]:
                raw = client.artifact_bytes(previous["id"], entry["name"])
                assert hashlib.sha256(raw).hexdigest() == entry["digest"]
    with sqlite3.connect(root / "metadata.sqlite3") as db:
        assert db.execute("PRAGMA user_version").fetchone() == (5,)


def test_tied_tree_leaf_uses_fitted_class_order(trained):
    import numpy as np
    from sklearn.tree import DecisionTreeClassifier

    from ml_workspace.inference_model import evaluate, parse_export

    client, runs, _, _ = trained
    recorded = json.loads(client.artifact_bytes(runs["tree"]["id"], EXPORT))
    features = np.zeros((6, 13))
    model = DecisionTreeClassifier(max_depth=3, random_state=42).fit(features, [2, 1, 0, 2, 1, 0])
    assert model.tree_.node_count == 1
    recorded["nodes"] = [{"kind": "leaf", "probabilities": model.tree_.value[0, 0].tolist()}]
    read = parse_export(json.dumps(recorded).encode())
    result = evaluate(read, features[0].tolist())
    assert result.predicted_class == model.predict(features[:1])[0] == 0
    assert result.probabilities == tuple(model.predict_proba(features[:1])[0])


def test_rehashed_inaccurate_tree_and_training_ranges_are_rejected(trained, tmp_path):
    from io import BytesIO

    from ml_workspace.inference_model import load_model
    from ml_workspace.service import WorkspaceService

    client, runs, _, _ = trained
    run = runs["tree"]
    service = WorkspaceService(Workspace.open(tmp_path / "workspace"))
    original = client.artifact_bytes(run["id"], EXPORT)
    for field in ("nodes", "training_ranges"):
        model = json.loads(original)
        if field == "nodes":
            model[field] = [{"kind": "leaf", "probabilities": [0.0, 0.0, 1.0]}]
        else:
            model[field][0]["min"] -= 1.0
        raw = json.dumps(model).encode()
        digest, size = service.store.put(BytesIO(raw))
        replacement = {
            **run,
            "artifacts": [
                {**entry, "digest": digest, "size_bytes": size}
                if entry["name"] == EXPORT
                else entry
                for entry in run["artifacts"]
            ],
        }
        with pytest.raises(InvalidInput, match="parity|training ranges disagree"):
            load_model(service, replacement)


def test_intelligence_uses_verified_analysis_and_preserves_scores(trained):
    client, runs, _, _ = trained
    ids = [runs[name]["id"] for name in ("tree", "logistic")]
    for identity, state in zip(ids, ("available", "unavailable")):
        reply = client.ask("Does this model support inference?", runs=[identity])
        assert reply["state"] == "answered"
        assert reply["message"].endswith("· " + state)
        item = reply["items"][0]
        assert client.inspect_evidence(item["citation"]) == item
    ranking = client.ask("Rank by validation_accuracy max", runs=ids)
    assert ranking["state"] == "answered"
    for record in runs.values():
        assert repr(record["metrics"]["validation_accuracy"]) in ranking["message"]
    assert client.inspect_evidence(ranking["items"][0]["citation"]) == ranking["items"][0]
    assert client.ask("Rank by validation_accuracy max", runs=ids[:1])["state"] == "ambiguous"
    assert client.search_evidence("tree", kind="model")["items"][0]["id"] == ids[0]


def test_registry_model_and_validation_path(trained):
    client, runs, fitted, _ = trained
    page = client.http.get("/api/v1/models", params={"limit": 1}).json()
    assert page["total"] == 2
    assert len(page["items"]) == 1
    tree = runs["tree"]
    target = f"/api/v1/models/{tree['id']}/model.pkl"
    detail = client.http.get(target).json()
    assert detail["capabilities"]["decision_path"]["state"] == "available"
    assert detail["artifact"]["digest"] != detail["inference"]["model_digest"]
    row = client.http.get(f"/api/v1/runs/{tree['id']}/predictions").json()["items"][0]
    path = client.http.get(f"{target}/decision-path/{row['row_index']}").json()
    assert path["recorded"]["predicted"] == row["predicted"]
    assert path["computed"]["predicted_class"] == row["predicted"]
    assert path["recorded"]["reference"] == row["reference"]
    import numpy as np

    estimator = fitted[1][0][-1]
    values = np.array([float(value) for value in path["features"].values()]).reshape(1, -1)
    assert [step["node"] for step in path["steps"]] + [path["leaf"]] == list(
        estimator.decision_path(values).indices
    )
    assert client.http.get(f"{target}/decision-path/1000").status_code == 404


def test_model_list_uses_registered_metadata_only(trained, monkeypatch):
    from ml_workspace.database import Database
    from ml_workspace.storage import BlobStore

    client, runs, _, _ = trained
    connect = Database.connect
    selects = []

    from contextlib import contextmanager

    @contextmanager
    def instrument(database, **kwargs):
        with connect(database, **kwargs) as db:
            db.set_trace_callback(
                lambda query: (
                    selects.append(query) if query.lstrip().startswith(("SELECT", "WITH")) else None
                )
            )
            yield db

    monkeypatch.setattr(Database, "connect", instrument)
    monkeypatch.setattr(BlobStore, "verify", lambda *_: pytest.fail("Unexpected blob read"))
    monkeypatch.setattr(BlobStore, "path", lambda *_: pytest.fail("Unexpected blob access"))
    result = client.http.get("/api/v1/models", params={"run_id": runs["tree"]["id"]})
    assert result.status_code == 200
    assert result.json()["total"] == 1
    assert len(selects) == 2
    assert client.http.get("/api/v1/models?limit=51").status_code == 422
