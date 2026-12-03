import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_discovery import client, snapshot  # noqa: F401

from ml_workspace.api import create_app
from ml_workspace.discovery import ReproductionReport, WorkspaceExplorer
from ml_workspace.errors import InvalidInput
from ml_workspace.storage import Workspace


def test_searchable_identity_and_parent(client, tmp_path):  # noqa: F811
    version = snapshot(client, tmp_path)
    parent = client.create_run(version["id"])
    client.finish_run(parent["id"])
    child = client.create_run(version["id"], parent_run_id=parent["id"])
    label = client.run_detail(parent["id"])["display_label"]
    assert client.list_runs(q=label)["items"][0]["id"] == parent["id"]
    row = client.list_runs(q=child["id"])["items"][0]
    assert row["parent_label"] == label
    assert row["reproduction_summary"]["reason"] == "unfinished"
    assert client.run_detail(parent["id"])["reproduction_summary"] is None


def test_metric_catalog_and_workspace_scope(client, tmp_path):  # noqa: F811
    run = client.create_run(snapshot(client, tmp_path)["id"])
    client.log_values(run["id"], metrics={"accuracy": 95, "rmse": 0})
    result = client.http.get("/api/v1/metric-keys?limit=1&offset=1").json()
    assert result["items"] == [{"name": "rmse"}]
    assert result["total"] == 2
    assert client.http.get("/api/v1/workspace").json()["preference_scope"]
    assert client.list_runs()["items"][0]["metric_units"] == {}
    assert client.http.get("/api/v1/metric-keys?limit=101").status_code == 422


def test_label_collision_and_immutable_inputs(client, tmp_path, monkeypatch):  # noqa: F811
    data = snapshot(client, tmp_path)
    # Keep creation times and the compact prefix identical in two real records.
    owner = client.create_run(data["id"], "same")
    client.finish_run(owner["id"])
    ids = iter(
        UUID("12345678-0000-0000-0000-" + end)
        for end in ("000000000001", "000000000002", "000000000003", "000000000004")
    )
    monkeypatch.setattr("ml_workspace.service.uuid4", lambda: next(ids))
    monkeypatch.setattr("ml_workspace.service.timestamp", lambda: "2026-01-01T00:00:00+00:00")
    runs = [client.create_run(data["id"], "same") for _ in range(2)]
    labels = [client.run_detail(r["id"])["display_label"] for r in runs]
    assert labels[0] == labels[1]
    assert {r["id"] for r in client.list_runs(q=labels[0])["items"]} == {r["id"] for r in runs}
    assert all(client.run_detail(r["id"])["id"] == r["id"] for r in runs)


def test_preferences_use_database_identity(tmp_path):
    def scope(root):
        with TestClient(create_app(Workspace.initialize(root).root)) as http:
            response = http.get("/api/v1/workspace")
            assert response.status_code == 200
            return response.json()["preference_scope"]

    first, second = tmp_path / "first", tmp_path / "second"
    assert scope(first) == scope(first)
    assert scope(first) != scope(second)


def test_paged_reads_have_constant_query_counts(client, tmp_path, monkeypatch):  # noqa: F811
    version_id = snapshot(client, tmp_path)["id"]
    run = client.create_run(version_id, "read budget")
    for start in (0, 60):
        client.log_values(
            run["id"], metrics={f"metric_{i:03d}": i for i in range(start, start + 60)}
        )
    client.finish_run(run["id"])
    for index in range(199):
        child = client.create_run(version_id, "read budget", parent_run_id=run["id"])
        if index % 2:
            client.finish_run(child["id"])

    statements = []
    connect = sqlite3.connect

    def traced_connect(*args, **kwargs):
        connection = connect(*args, **kwargs)
        connection.set_trace_callback(statements.append)
        return connection

    monkeypatch.setattr(sqlite3, "connect", traced_connect)

    def forbid_artifact_read(*args):
        pytest.fail("List and metric catalog reads must use SQLite metadata only.")

    monkeypatch.setattr("ml_workspace.service.WorkspaceService.read_artifact", forbid_artifact_read)
    monkeypatch.setattr("ml_workspace.storage.BlobStore.path", forbid_artifact_read)

    def select_count():
        return sum(statement.lstrip().upper().startswith("SELECT") for statement in statements)

    for limit in (1, 100):
        statements.clear()
        page = client.list_runs(limit=limit, offset=100)
        assert page["total"] == 200
        assert len(page["items"]) == limit
        assert any(row["parent_run_id"] == run["id"] for row in page["items"])
        assert select_count() == 4

    statements.clear()
    response = client.http.get("/api/v1/metric-keys?limit=100&offset=100")
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 120
    assert [row["name"] for row in page["items"]] == [f"metric_{i:03d}" for i in range(100, 120)]
    assert select_count() == 2


def test_verification_serializes_and_invalidates(monkeypatch):
    explorer = WorkspaceExplorer(None)
    child = {
        "id": "child",
        "parent_run_id": "parent",
        "status": "COMPLETED",
        "artifacts": [{"name": "reproduction.json"}],
    }
    entered, release = Event(), Event()
    calls = []

    def check(record):
        calls.append(record["id"])
        if len(calls) > 1:
            raise InvalidInput("damaged evidence")
        entered.set()
        assert release.wait(5)
        return ReproductionReport(
            run_id="child",
            parent_run_id="parent",
            absolute_tolerance=1e-9,
            absolute_errors={},
            matched=True,
        )

    monkeypatch.setattr(explorer, "_reproduction_report", check)
    with ThreadPoolExecutor(2) as pool:
        older = pool.submit(explorer.verify, child)
        assert entered.wait(5)
        newer = pool.submit(explorer.verify, child)
        assert explorer.summary(child)["reason"] == "awaiting_verification"
        release.set()
        older.result()
        with pytest.raises(InvalidInput):
            newer.result()
    summary = explorer.summary(child)
    assert summary["outcome"] == "not_checked" and summary["reason"] == "evidence_invalid"
    assert summary["verified_at"]
    assert WorkspaceExplorer(None).summary(child)["reason"] == "awaiting_verification"
