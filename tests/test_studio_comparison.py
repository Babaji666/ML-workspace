"""Synthetic validation observations. No estimator or training worker."""

import io
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace
from ml_workspace.studio_recipes import EVIDENCE_NAME, partition
from ml_workspace.studio_runs import claim, publish

URL = "/api/v1/comparisons"


def seed_pair(tmp_path, class_names=("0", "1")):
    workspace = Workspace.initialize(tmp_path / "workspace")
    service = WorkspaceService(workspace)
    service.database.migrate()
    raw = ("x,y\n" + "".join(f"{i},{class_names[i // 15]}\n" for i in range(30))).encode()
    version = service.ingest(io.BytesIO(raw), "test", "data.csv", str(uuid4()))

    def record(
        candidate=False,
        mutate=None,
        source=version,
        target="y",
        recipe="decision-tree",
        operation=None,
    ):
        operation = operation or uuid4()
        config = dict(
            operation_id=str(operation),
            dataset_version_id=source["id"],
            experiment="test",
            features=["x"],
            target=target,
            recipe=recipe,
            seed=42,
            parameters={"max_depth": 2 if candidate else 1}
            if recipe == "decision-tree"
            else {"max_iter": 100}
            if recipe == "logistic"
            else {"epochs": 1},
        )
        claim(service, operation, config)
        labels = [name for name in class_names for _ in range(15)]
        split = partition(labels, 42)
        assert split["validation"] == [6, 12, 14, 19, 21, 22]
        predictions = "010110" if candidate else "001000"
        evidence = dict(
            schema_version=1,
            task="classification",
            recipe_revision=1,
            preprocessing="passthrough" if recipe == "decision-tree" else "standard scaling",
            classes=list(class_names),
            split=split,
            environment={
                "python": "fixture",
                "platform": "test",
                "numpy": "1",
                "scikit-learn": "1",
                "ml-workspace-local": "1",
            },
            metrics={
                "validation_accuracy": 4 / 6 if candidate else 2 / 6,
                "validation_f1_macro": 2 / 3 if candidate else 1 / 4,
            },
            predictions=[
                dict(
                    index=i,
                    observed=labels[i],
                    predicted=class_names[int(p)],
                    probabilities=[1.0, 0.0] if p == "0" else [0.0, 1.0],
                )
                for i, p in zip(split["validation"], predictions, strict=True)
            ],
        )
        evidence.update(
            {k: config[k] for k in ("recipe", "target", "features", "parameters", "seed")}
        )
        if mutate:
            mutate(evidence)
        publish(service, operation.hex, source["digest"], evidence, b"synthetic-only")
        return operation.hex

    return workspace, service, record, raw


@pytest.fixture
def pair(tmp_path):
    workspace, service, record, raw = seed_pair(tmp_path)
    with TestClient(create_app(workspace.root)) as client:
        yield client, service, record, raw


def test_studio_pair(pair):
    client, _, record, _ = pair
    a, b = record(), record(True)
    for left, right, sign in [(a, b, 1), (b, a, -1)]:
        params = dict(left=left, right=right)
        report = client.get(URL, params=params).json()
        assert report["comparable"], report
        assert report["delta_right_minus_left"] == pytest.approx(
            {"validation_accuracy": sign / 3, "validation_f1_macro": sign * 5 / 12}
        )
        page = client.get(URL + "/predictions", params=params).json()
        assert page["summary"] == dict(
            validation_rows=6,
            both_correct=1,
            both_incorrect=1,
            left_only_correct=2 - sign,
            right_only_correct=2 + sign,
            different_predicted_labels=4,
            different_correctness=4,
        )
        assert [r["row_index"] for r in page["items"]] == [12, 14, 19, 21]
        assert client.get(URL + "/predictions/12", params=params).json()["features"] == {"x": "12"}
        assert client.get(URL + "/predictions/7", params=params).status_code == 404


def test_missing_rows(pair):
    client, _, record, _ = pair
    params = dict(left=record(), right=record(True, lambda e: e.pop("predictions")))
    assert client.get(URL, params=params).json()["comparable"]
    result = client.get(URL + "/predictions", params=params).json()
    assert result["state"] == "unavailable" and result["missing"] == ["right"]


@pytest.mark.parametrize(
    "change",
    [
        lambda e: e["predictions"].reverse(),
        lambda e: e["predictions"].pop(),
        lambda e: e["predictions"][0].update(index=12),
        lambda e: e["predictions"][0].update(observed="1"),
        lambda e: e["predictions"][0].update(predicted="other"),
        lambda e: e["predictions"][0].update(probabilities=[0.0, 1.0]),
        lambda e: e["split"].update(validation=e["split"]["test"]),
        lambda e: e["split"]["validation"].reverse(),
        lambda e: e.update(classes=["1", "0"]),
        lambda e: e.update(recipe_revision=2),
        lambda e: e.update(partition="test"),
        lambda e: e.update(target="x"),
        lambda e: e["metrics"].update(validation_f1_macro=1.0),
        lambda e: e.update(predictions=None),
    ],
)
def test_invalid_record(pair, change):
    client, _, record, _ = pair
    params = dict(left=record(), right=record(True, change))
    assert client.get(URL, params=params).json()["delta_right_minus_left"] == {}
    assert client.get(URL + "/predictions", params=params).json()["state"] == "incompatible"


@pytest.mark.parametrize("different_bytes", [False, True])
def test_snapshot(pair, different_bytes):
    client, service, record, raw = pair
    other = service.ingest(
        io.BytesIO(raw.replace(b"0,0", b"9,0", 1) if different_bytes else raw),
        "new",
        "new.csv",
        str(uuid4()),
    )
    params = dict(left=record(), right=record(True, source=other))
    assert not client.get(URL, params=params).json()["comparable"]


@pytest.mark.parametrize("damage", ["FAILED", "RUNNING", "owner", "stale", "corrupt", "missing"])
def test_provenance(pair, damage):
    client, service, record, _ = pair
    a, b = record(), record(True)
    with service.database.connect() as db:
        if damage in ("FAILED", "RUNNING"):
            db.execute("UPDATE runs SET status=? WHERE id=?", (damage, b))
        elif damage == "owner":
            db.execute("DELETE FROM run_logs WHERE run_id=?", (b,))
        elif damage == "stale":
            db.execute(
                "UPDATE artifacts SET digest=(SELECT digest FROM artifacts "
                "WHERE run_id=? AND name=?) WHERE run_id=? AND name=?",
                (a, EVIDENCE_NAME, b, EVIDENCE_NAME),
            )
        elif damage == "missing":
            db.execute("DELETE FROM artifacts WHERE run_id=? AND name=?", (b, EVIDENCE_NAME))
        else:
            digest = db.execute(
                "SELECT digest FROM artifacts WHERE run_id=? AND name=?", (b, EVIDENCE_NAME)
            ).fetchone()[0]
            service.store.path(digest).write_bytes(b"broken")
    reply = client.get(URL, params=dict(left=a, right=b))
    if damage == "corrupt":
        assert reply.status_code == 500
    else:
        assert not reply.json()["comparable"]


@pytest.mark.parametrize("metric", ["validation_accuracy", "validation_f1_macro"])
def test_metric_only_denominator(pair, metric):
    client, _, record, _ = pair

    def invalid(evidence):
        evidence.pop("predictions")
        evidence["metrics"][metric] = 0.51

    params = dict(left=record(), right=record(True, invalid))
    assert not client.get(URL, params=params).json()["comparable"]


def test_pair_read_budget(pair, monkeypatch):
    from ml_workspace import studio_comparison

    client, _, record, _ = pair
    params = dict(left=record(), right=record(True))
    reads = []
    original = studio_comparison._verified_bytes

    def counted(service, entry, limit):
        reads.append(entry.get("name", "snapshot"))
        return original(service, entry, limit)

    monkeypatch.setattr(studio_comparison, "_verified_bytes", counted)
    assert client.get(URL + "/predictions", params=params).json()["state"] == "available"
    assert reads == ["snapshot", EVIDENCE_NAME, EVIDENCE_NAME]


def test_tracking_only_run_cannot_supply_studio_evidence(pair):
    client, service, record, _ = pair
    a = record()
    legacy = service.create_run(service.run(a)["dataset_version_id"], "tracking", None)
    params = dict(left=a, right=legacy["id"])
    assert client.get(URL, params=params).json()["delta_right_minus_left"] == {}
    assert client.get(URL + "/predictions", params=params).json()["state"] == "incompatible"


@pytest.mark.parametrize("classes", [("-3", "10", "2"), ("01", "1", "réussi")])
def test_multiclass_recipes_and_exact_labels(pair, classes):
    client, service, record, _ = pair
    raw = ("x,y\n" + "".join(f"{i},{classes[i // 15]}\n" for i in range(45))).encode()
    version = service.ingest(io.BytesIO(raw), "multi", "multi.csv", str(uuid4()))

    def multiclass(evidence, correct):
        labels = [c for c in classes for _ in range(15)]
        evidence["classes"] = sorted(classes)
        evidence["split"] = partition(labels, 42)
        evidence["predictions"] = []
        for index in evidence["split"]["validation"]:
            observed = labels[index]
            predicted = observed if correct else classes[(classes.index(observed) + 1) % 3]
            evidence["predictions"].append(
                dict(
                    index=index,
                    observed=observed,
                    predicted=predicted,
                    probabilities=[float(c == predicted) for c in sorted(classes)],
                )
            )
        evidence["metrics"] = dict(
            validation_accuracy=float(correct),
            validation_f1_macro=float(correct),
        )

    a = record(source=version, mutate=lambda e: multiclass(e, False))

    def with_history(evidence):
        multiclass(evidence, True)
        evidence["history"] = {
            "version": 1,
            "step_label": "Epoch",
            "steps": [1],
            "metrics": [
                {
                    "name": name,
                    "unit": unit,
                    "series": [
                        {"name": split, "values": [value]} for split in ("Training", "Validation")
                    ],
                }
                for name, unit, value in [
                    ("Accuracy", "fraction", 1.0),
                    ("Log loss", "number", 0.2),
                ]
            ],
        }

    b = record(source=version, mutate=with_history, recipe="sgd")
    c = record(source=version, mutate=lambda e: multiclass(e, True), recipe="logistic")
    assert client.get(URL, params=dict(left=b, right=c)).json()["delta_right_minus_left"] == {
        "validation_accuracy": 0,
        "validation_f1_macro": 0,
    }

    def metrics_only(evidence):
        with_history(evidence)
        evidence.pop("predictions")

    metrics_run = record(source=version, mutate=metrics_only, recipe="sgd")
    metric_params = dict(left=a, right=metrics_run)
    assert client.get(URL, params=metric_params).json()["comparable"]
    assert client.get(
        URL + "/predictions", params=metric_params | {"include_class_labels": True}
    ).json()["missing"] == ["right"]
    params = dict(left=a, right=b)
    report = client.get(URL, params=params).json()
    assert report["delta_right_minus_left"] == {"validation_accuracy": 1, "validation_f1_macro": 1}
    page = client.get(URL + "/predictions", params=params).json()
    if classes[0] == "01":
        assert page["state"] == "unavailable"
    else:
        assert {item["observed"] for item in page["items"]} == {-3, 2, 10}
        assert "class_labels" not in page
    page = client.get(URL + "/predictions", params=params | {"include_class_labels": True}).json()
    assert page["summary"]["right_only_correct"] == 9
    assert {page["class_labels"][str(item["observed"])] for item in page["items"]} == set(classes)
    row = page["items"][0]["row_index"]
    detail = client.get(
        URL + f"/predictions/{row}", params=params | {"include_class_labels": True}
    ).json()
    assert detail["class_labels"] == page["class_labels"]


def test_registry_identity_is_metadata_only(pair, monkeypatch):
    import sqlite3

    client, _, record, _ = pair
    runs = {record(), record(True)}
    statements = []
    connect = sqlite3.connect

    def traced(*args, **kwargs):
        connection = connect(*args, **kwargs)
        connection.set_trace_callback(statements.append)
        return connection

    def forbid(*args, **kwargs):
        pytest.fail("Registry list must not open artifact files.")

    monkeypatch.setattr(sqlite3, "connect", traced)
    monkeypatch.setattr("ml_workspace.storage.BlobStore.path", forbid)
    response = client.get("/api/v1/models", params={"limit": 2})
    assert response.status_code == 200
    assert {item["run_id"] for item in response.json()["items"]} == runs
    assert all(
        item["started_at"] and item["parent_run_id"] is None for item in response.json()["items"]
    )
    assert sum(sql.lstrip().upper().startswith(("SELECT", "WITH")) for sql in statements) == 2
