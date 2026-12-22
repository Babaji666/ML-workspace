import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.errors import InvalidInput
from ml_workspace.storage import Workspace
from ml_workspace.studio_recipes import read_inputs


@pytest.mark.parametrize("value", ["réussi", "nan", "inf", ""])
def test_feature_error_identifies_column_and_data_row(value):
    raw = f"x,y,z\n0,1,a\n1,{value},b\n".encode()
    with pytest.raises(InvalidInput, match="Feature 'y'.*data row 2"):
        read_inputs(raw, {"target": "z", "features": ["x", "y"]})


@pytest.fixture
def workspace(tmp_path):
    return Workspace.initialize(tmp_path / "workspace")


def dataset(client, name, content):
    response = client.post(
        "/api/v1/dataset-versions",
        data={"name": name, "operation_id": str(uuid4())},
        files={"file": ("data.csv", content, "text/csv")},
    )
    assert response.status_code in (200, 201), response.text
    return response.json()["id"]


def wait_for_job(client, operation):
    for _ in range(200):
        reply = client.get(f"/api/v1/studio/jobs/{operation}")
        assert reply.status_code == 200, reply.text
        result = reply.json()
        if result["phase"] in ("completed", "failed", "cancelled"):
            return result
        time.sleep(0.05)
    pytest.fail("Studio job did not terminate")


@pytest.mark.parametrize("recipe", ["decision-tree", "logistic"])
def test_imported_training_and_idempotent_start(workspace, recipe):
    headers = "level,target,duration" if recipe == "decision-tree" else "sensor,outcome,voltage"
    target = headers.split(",")[1]
    features = [headers.split(",")[2], headers.split(",")[0]]
    identities = ("ready", "paused") if recipe == "decision-tree" else ("Ñandú", "owl")
    csv = (
        headers
        + "\n"
        + "".join(f"{i / 10},{identities[i % 2]},{i % 2 * 2 + i / 100}\n" for i in range(60))
    )
    with TestClient(
        create_app(workspace.root, local_port=8011), base_url="http://localhost:8011"
    ) as client:
        version = dataset(client, recipe, csv.encode())
        catalog = client.get("/api/v1/studio/recipes")
        assert catalog.status_code == 200
        operation = str(uuid4())
        config = {
            "operation_id": operation,
            "dataset_version_id": version,
            "experiment": "Studio test",
            "recipe": recipe,
            "target": target,
            "features": features,
            "seed": 42,
            "parameters": {},
        }
        first = client.post("/api/v1/studio/jobs", json=config)
        assert first.status_code == 202, first.text
        assert (
            client.post("/api/v1/studio/jobs", json=config).json()["run_id"]
            == first.json()["run_id"]
        )
        result = wait_for_job(client, operation)
        assert result["phase"] == "completed", result
        run = result["run_id"]
        evaluation = client.get(f"/api/v1/studio/jobs/{operation}/evaluation").json()
        assert evaluation["features"] == features
        assert evaluation["classes"] == sorted(identities)
        assert set(evaluation["split"]["test"]).isdisjoint(
            row["index"] for row in evaluation["predictions"]
        )
        assert evaluation["metrics"]["validation_accuracy"] == 1
        assert client.get("/api/v1/models", params={"run_id": run}).json()["total"] == 1
        url = f"/api/v1/runs/{run}/playground"
        meta = client.get(url).json()
        if recipe == "logistic":
            assert meta["state"] == "unavailable"
            return
        assert meta["state"] == "available", meta
        assert meta["classes"] == sorted(identities)
        assert [f["name"] for f in meta["features"]] == features
        for row in evaluation["predictions"]:
            i = row["index"]
            response = client.post(
                url + "/predict",
                json=dict(
                    expected_model_digest=meta["model_digest"],
                    expected_evaluator_revision=meta["evaluator_revision"],
                    features={"level": i / 10, "duration": i % 2 * 2 + i / 100},
                ),
            )
            assert response.json()["receipt"]["predicted_class"] == row["predicted"], response.text


def test_restart_recovers_only_registered_ownership(workspace):
    from ml_workspace.service import STUDIO_KEY, WorkspaceService
    from ml_workspace.studio_runs import claim

    operation = uuid4()
    service = WorkspaceService(workspace)
    url = "http://localhost:8011"
    with TestClient(create_app(workspace.root, local_port=8011), base_url=url) as client:
        version = dataset(client, "test", b"feature,label\n1,a\n")
        unrelated = service.create_run(version, "SDK")
    with service.database.connect() as db:
        db.execute(
            "INSERT INTO parameters VALUES (?, ?, ?)", (unrelated["id"], STUDIO_KEY, '"old"')
        )
    assert claim(
        service,
        operation,
        {"dataset_version_id": version, "experiment": "Studio", "recipe": "decision-tree"},
    )
    with TestClient(create_app(workspace.root, local_port=8011), base_url=url) as client:
        interrupted = client.get(f"/api/v1/studio/jobs/{operation}").json()
        assert interrupted["phase"] == "failed"
        assert "interrupted" in interrupted["detail"]
        assert service.run(unrelated["id"])["status"] == "RUNNING"
        assert client.get(f"/api/v1/studio/jobs/{unrelated['id']}").status_code == 404


def test_real_worker_cancellation_is_retry_safe(workspace):
    with TestClient(
        create_app(workspace.root, local_port=8011), base_url="http://localhost:8011"
    ) as client:
        rows = "signal,label\n" + "".join(f"{i},{['cold', 'hot'][i % 2]}\n" for i in range(6000))
        version = dataset(client, "cancel", rows.encode())
        operation = str(uuid4())
        config = {
            "operation_id": operation,
            "dataset_version_id": version,
            "experiment": "Cancel",
            "recipe": "decision-tree",
            "target": "label",
            "features": ["signal"],
            "seed": 0,
        }
        assert client.post("/api/v1/studio/jobs", json=config).status_code == 202
        for _ in range(2):
            result = client.post(f"/api/v1/studio/jobs/{operation}/cancel")
            assert result.status_code == 200
        assert wait_for_job(client, operation)["phase"] == "cancelled"
        assert client.get(f"/api/v1/studio/jobs/{operation}/evaluation").status_code == 409
        config["operation_id"] = str(uuid4())
        assert client.post("/api/v1/studio/jobs", json=config).status_code == 202
        assert wait_for_job(client, config["operation_id"])["phase"] == "completed"


def test_sgd_measures_real_epochs(workspace):
    with TestClient(
        create_app(workspace.root, local_port=8011), base_url="http://localhost:8011"
    ) as client:
        version = dataset(client, "fault sensor", b"class,voltage\n" + b"on,3\noff,0\n" * 30)
        operation = str(uuid4())
        request = {
            "operation_id": operation,
            "dataset_version_id": version,
            "experiment": "Epoch test",
            "recipe": "sgd",
            "target": "class",
            "features": ["voltage"],
            "seed": 11,
            "parameters": {"epochs": 6},
        }
        assert client.post("/api/v1/studio/jobs", json=request).status_code == 202
        result = wait_for_job(client, operation)
        assert result["phase"] == "completed", result
        recorded = client.get(f"/api/v1/studio/jobs/{operation}/evaluation").json()
        history = recorded["history"]
        assert history["steps"] == list(range(1, 7))
        accuracy, loss = history["metrics"]
        assert accuracy["series"][1]["values"][-1] == recorded["metrics"]["validation_accuracy"]
        assert len(set(loss["series"][1]["values"])) > 1
        artifact = client.get(f"/api/v1/runs/{result['run_id']}/artifacts/metric-history.json")
        assert artifact.json() == history


def crashed_worker(connection, ready, *_):
    import os

    with connection:
        if ready.wait(5):
            os._exit(17)


def test_worker_crash_releases_admission_without_publishing(workspace, monkeypatch):
    from ml_workspace import studio

    monkeypatch.setattr(studio, "worker", crashed_worker)
    with TestClient(
        create_app(workspace.root, local_port=8011), base_url="http://localhost:8011"
    ) as client:
        version = dataset(client, "crash fixture", b"x,y\n" + b"0,no\n1,yes\n" * 30)
        config = {
            "dataset_version_id": version,
            "experiment": "Crash",
            "recipe": "logistic",
            "target": "y",
            "features": ["x"],
            "seed": 0,
        }
        for _ in range(2):
            operation = str(uuid4())
            config["operation_id"] = operation
            response = client.post("/api/v1/studio/jobs", json=config)
            assert response.status_code == 202
            result = wait_for_job(client, operation)
            assert result["phase"] == "failed"
            assert (
                client.get("/api/v1/models", params={"run_id": result["run_id"]}).json()["total"]
                == 0
            )
