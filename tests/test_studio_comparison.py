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


@pytest.fixture
def pair(tmp_path):
    workspace = Workspace.initialize(tmp_path / "workspace")
    service = WorkspaceService(workspace)
    service.database.migrate()
    raw = ("x,y\n" + "".join(f"{i},{i // 15}\n" for i in range(30))).encode()
    version = service.ingest(io.BytesIO(raw), "test", "data.csv", str(uuid4()))

    def record(candidate=False, mutate=None, source=version, target="y"):
        operation = uuid4()
        config = dict(
            operation_id=str(operation),
            dataset_version_id=source["id"],
            experiment="test",
            features=["x"],
            target=target,
            recipe="decision-tree",
            seed=42,
            parameters={"max_depth": 2 if candidate else 1},
        )
        claim(service, operation, config)
        labels = ["0"] * 15 + ["1"] * 15
        split = partition(labels, 42)
        assert split["validation"] == [6, 12, 14, 19, 21, 22]
        predictions = "010110" if candidate else "001000"
        evidence = dict(
            schema_version=1,
            task="classification",
            recipe_revision=1,
            preprocessing="passthrough",
            classes=["0", "1"],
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
                    predicted=p,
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
