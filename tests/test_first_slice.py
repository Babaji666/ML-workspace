import csv
import hashlib
import io
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from ml_workspace import Client
from ml_workspace.api import create_app
from ml_workspace.database import Database
from ml_workspace.errors import InvalidInput
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import BlobStore, Workspace

CSV = b"feature,target\n1,0\n2,1\n"


def storage_report(verified, orphans=()):
    return {
        "status": "warnings" if orphans else "healthy",
        "verified_blobs": verified,
        "counts": dict(missing=0, damaged=0, unreferenced=len(orphans), temporary=0),
        "missing_blobs": [],
        "damaged_blobs": [],
        "orphan_blobs": list(orphans),
        "temporary_files": [],
    }


@pytest.fixture
def workspace(tmp_path):
    workspace = Workspace.initialize(tmp_path / "workspace")
    Database(workspace).migrate()
    return workspace


def upload(client, content=CSV, operation_id=None, name="example"):
    return client.post(
        "/api/v1/dataset-versions",
        data={"name": name, "operation_id": operation_id or str(uuid4())},
        files={"file": ("data.csv", content, "text/csv")},
    )


def start(client, version_id):
    response = client.post("/api/v1/runs", json={"dataset_version_id": version_id})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_complete_flow_survives_restart_and_source_changes(workspace, tmp_path):
    source = tmp_path / "source.csv"
    source.write_bytes(CSV)
    with TestClient(create_app(workspace.root)) as api:
        # Exercise the public SDK over the same transport used by a real HTTP client.
        with Client(transport=httpx.MockTransport(lambda request: api.send(request))) as sdk:
            version = sdk.ingest_csv(source, "example")
            run = sdk.create_run(version["id"])
            sdk.log_values(run["id"], parameters={"seed": 42}, metrics={"score": 0.8})
            sdk.finish_run(run["id"])
    source.write_bytes(b"changed")
    source.unlink()
    with TestClient(create_app(workspace.root)) as api:
        result = api.get(f"/api/v1/runs/{run['id']}").json()
        assert result["status"] == "COMPLETED"
        assert result["parameters"] == {"seed": 42}
        assert result["metrics"] == {"score": 0.8}
        assert result["dataset_version"]["digest"] == hashlib.sha256(CSV).hexdigest()
        assert BlobStore(workspace).path(version["digest"]).read_bytes() == CSV


def test_import_retry_and_logical_versions(workspace):
    with TestClient(create_app(workspace.root)) as api:
        operation_id = str(uuid4())
        first = upload(api, operation_id=operation_id).json()
        retry = upload(api, operation_id=operation_id).json()
        second = upload(api).json()
        assert retry["id"] == first["id"]
        assert second["id"] != first["id"]
        assert second["digest"] == first["digest"]
        assert upload(api, name="other", operation_id=operation_id).status_code == 409
        assert api.get("/api/v1/storage/check").json() == storage_report(1)


def test_parent_must_be_completed_and_share_dataset_and_experiment(workspace):
    with TestClient(create_app(workspace.root)) as api:
        version = upload(api).json()["id"]
        parent = start(api, version)
        body = {"dataset_version_id": version, "parent_run_id": parent}
        assert api.post("/api/v1/runs", json=body).status_code == 409
        api.post(f"/api/v1/runs/{parent}/finish", json={}).raise_for_status()
        assert api.post("/api/v1/runs", json={**body, "experiment": "other"}).status_code == 409
        other = upload(api).json()["id"]
        assert (
            api.post("/api/v1/runs", json={**body, "dataset_version_id": other}).status_code == 409
        )
        assert (
            api.post("/api/v1/runs", json={**body, "parent_run_id": "missing"}).status_code == 404
        )
        assert api.post("/api/v1/runs", json=body).json()["parent_run_id"] == parent


def test_rerun_operation_binding_rolls_back_duplicates_and_survives_restart(workspace):
    base = "http://127.0.0.1"
    with TestClient(create_app(workspace.root), base_url=base) as api:
        version = upload(api).json()["id"]
        parent = start(api, version)
        other = start(api, version)
        for run_id in (parent, other):
            api.post(f"/api/v1/runs/{run_id}/finish", json={}).raise_for_status()
        token = str(uuid4())
        body = {
            "dataset_version_id": version,
            "parent_run_id": parent,
            "rerun_operation_id": token,
        }
        child = api.post("/api/v1/runs", json=body).json()["id"]
        assert api.post("/api/v1/runs", json=body).status_code == 409
        endpoint = f"/api/v1/runs/{parent}/rerun"
        params = {"operation_id": token}
        assert api.post(endpoint, params=params).status_code == 409
        assert api.post(f"/api/v1/runs/{other}/rerun", params=params).status_code == 409
        result = {
            "run_id": child,
            "parent_run_id": parent,
            "absolute_errors": {},
            "absolute_tolerance": 1e-9,
            "matched": True,
        }
        api.post(
            f"/api/v1/runs/{child}/artifacts",
            data={"name": "reproduction.json"},
            files={"file": ("reproduction.json", json.dumps(result), "application/json")},
        ).raise_for_status()
        api.post(f"/api/v1/runs/{child}/finish", json={}).raise_for_status()

    with TestClient(create_app(workspace.root), base_url=base) as api:
        recovered = api.post(endpoint, params=params)
        assert recovered.status_code == 201
        assert recovered.json() == result
        assert api.get("/api/v1/runs", params={"parent_run_id": parent}).json()["total"] == 1


@pytest.mark.parametrize(
    ("content", "detail"),
    [
        (b"", "CSV must have a non-empty header for each column."),
        (b"a,\n1,2", "CSV must have a non-empty header for each column."),
        (b"a,a\n1,2", "CSV column names must be unique."),
        (b"a,b\n", "CSV must contain at least one data row."),
        (b"a,b\n1\n", "CSV record 2 has the wrong column count."),
        (b"a,b\n1,2,3\n", "CSV record 2 has the wrong column count."),
        (b'a,b\n1,"unfinished', "Expected a valid UTF-8 CSV with a header: unexpected end of data"),
        (
            b"a\n\xff",
            "Expected a valid UTF-8 CSV with a header: "
            "'utf-8' codec can't decode byte 0xff in position 2: invalid start byte",
        ),
        (
            b"a\n" + b"x" * 140000,
            "Expected a valid UTF-8 CSV with a header: field larger than field limit (131072)",
        ),
    ],
    ids=[
        "empty",
        "blank-header",
        "duplicate-header",
        "header-only",
        "short-row",
        "long-row",
        "invalid-quotes",
        "invalid-utf8",
        "oversized-field",
    ],
)
def test_rejected_csv_leaves_no_files(workspace, content, detail):
    with TestClient(create_app(workspace.root)) as api:
        before = api.get("/api/v1/dataset-versions").json()["total"]
        response = upload(api, content)
        assert response.status_code == 422
        assert response.json()["detail"] == detail
        assert api.get("/api/v1/dataset-versions").json()["total"] == before
        assert not list(workspace.blobs.glob("upload-*"))
        assert api.get("/api/v1/storage/check").json() == storage_report(0)


def test_rejected_csv_preserves_shared_blob(workspace):
    with TestClient(create_app(workspace.root)) as api:
        version = upload(api).json()
        old_limit = csv.field_size_limit(3)
        try:
            assert upload(api).status_code == 422
        finally:
            csv.field_size_limit(old_limit)
        response = api.get(f"/api/v1/dataset-versions/{version['id']}/content")
        assert response.status_code == 200
        assert response.content == CSV
        assert hashlib.sha256(response.content).hexdigest() == version["digest"]
        assert api.get("/api/v1/dataset-versions").json()["total"] == 1
        assert api.get("/api/v1/storage/check").json() == storage_report(1)
        assert not list(workspace.blobs.glob("upload-*"))


def test_stream_size_limit_cleans_temporary_file(workspace):
    class OversizedStream:
        remaining = 100 * 1024 * 1024 + 1

        def read(self, size):
            assert self.remaining, "Storage requested more bytes after exceeding the limit"
            count = min(size, self.remaining)
            self.remaining -= count
            return b"x" * count

    source = OversizedStream()
    with pytest.raises(InvalidInput, match="File exceeds the 100 MiB import limit"):
        WorkspaceService(workspace).ingest(source, "example", "data.csv", str(uuid4()))
    assert source.remaining == 0
    assert not list(workspace.blobs.iterdir())


def test_unexpected_csv_parser_failure_cleans_files(workspace, monkeypatch):
    def broken_reader(*args, **kwargs):
        raise RuntimeError("simulated parser failure")

    monkeypatch.setattr(csv, "reader", broken_reader)
    with pytest.raises(RuntimeError, match="simulated parser failure"):
        WorkspaceService(workspace).ingest(io.BytesIO(CSV), "example", "data.csv", str(uuid4()))
    assert not list(workspace.blobs.iterdir())


def test_failed_metadata_commit_reports_published_blob(workspace):
    database = Database(workspace)
    # The deferred foreign key allows the INSERT, then fails when SQLite commits.
    with database.connect() as connection:
        connection.executescript("""
            CREATE TABLE commit_probe (
                id TEXT REFERENCES dataset_versions(id) DEFERRABLE INITIALLY DEFERRED
            );
            CREATE TRIGGER fail_on_commit AFTER INSERT ON dataset_versions BEGIN
                INSERT INTO commit_probe VALUES ('missing-version');
            END;
        """)
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        WorkspaceService(workspace).ingest(io.BytesIO(CSV), "example", "data.csv", str(uuid4()))
    with TestClient(create_app(workspace.root)) as api:
        assert api.get("/api/v1/dataset-versions").json()["total"] == 0
        response = api.get("/api/v1/storage/check")
        assert response.status_code == 200
        assert response.json() == storage_report(0, [hashlib.sha256(CSV).hexdigest()])
    assert not list(workspace.blobs.glob("upload-*"))


def test_values_are_atomic_and_finished_runs_are_closed(workspace):
    with TestClient(create_app(workspace.root)) as api:
        run_id = start(api, upload(api).json()["id"])
        path = f"/api/v1/runs/{run_id}"
        assert api.post(path + "/values", json={"parameters": {"seed": 42}}).status_code == 200
        assert api.post(path + "/values", json={"parameters": {"seed": 42}}).status_code == 200
        response = api.post(path + "/values", json={"parameters": {"new": 1, "seed": 99}})
        assert response.status_code == 409
        assert api.get(path).json()["parameters"] == {"seed": 42}
        assert api.post(path + "/finish", json={}).status_code == 200
        assert api.post(path + "/finish", json={}).status_code == 200
        assert api.post(path + "/finish", json={"status": "FAILED"}).status_code == 409
        assert api.post(path + "/values", json={"metrics": {"score": 1}}).status_code == 409


def test_invalid_ids_and_values(workspace):
    with TestClient(create_app(workspace.root)) as api:
        assert api.get("/api/v1/runs/missing").status_code == 404
        assert api.post("/api/v1/runs", json={"dataset_version_id": "missing"}).status_code == 404
        run_id = start(api, upload(api).json()["id"])
        path = f"/api/v1/runs/{run_id}"
        for body in [
            {"parameters": {"bad": []}},
            {"metrics": {"bad": True}},
            {"metrics": {"bad": "0.5"}},
            {"parameters": {" ": 1}},
        ]:
            assert api.post(path + "/values", json=body).status_code == 422
        response = api.post(
            path + "/values",
            content='{"metrics":{"score":NaN}}',
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422
        assert api.post(path + "/finish", json={"status": "RUNNING"}).status_code == 422


def test_partial_copy_cleans_temporary_file(workspace):
    class BrokenSource:
        calls = 0

        def read(self, size):
            self.calls += 1
            if self.calls == 1:
                return b"partial"
            raise OSError("simulated read failure")

    with pytest.raises(OSError, match="simulated"):
        WorkspaceService(workspace).ingest(BrokenSource(), "example", "data.csv", str(uuid4()))
    assert list(workspace.blobs.iterdir()) == []


def test_metadata_failure_leaves_detectable_orphan(workspace, monkeypatch):
    service = WorkspaceService(workspace)

    def broken_connection():
        raise sqlite3.OperationalError("simulated commit failure")

    monkeypatch.setattr(service.database, "connect", broken_connection)
    with pytest.raises(sqlite3.OperationalError):
        service.ingest(io.BytesIO(CSV), "example", "data.csv", str(uuid4()))
    assert WorkspaceService(workspace).check()["orphan_blobs"] == [hashlib.sha256(CSV).hexdigest()]
    with Database(workspace).connect() as connection:
        assert connection.execute("SELECT count(*) FROM dataset_versions").fetchone()[0] == 0


def test_concurrent_retries_produce_one_version(workspace):
    operation = str(uuid4())

    def ingest(_):
        return WorkspaceService(workspace).ingest(io.BytesIO(CSV), "example", "data.csv", operation)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(ingest, range(8)))
    assert len({result["id"] for result in results}) == 1


def test_corrupt_blob_blocks_run_creation(workspace):
    with TestClient(create_app(workspace.root)) as api:
        version = upload(api).json()
        BlobStore(workspace).path(version["digest"]).write_bytes(b"tampered")
        response = api.post("/api/v1/runs", json={"dataset_version_id": version["id"]})
        assert response.status_code == 500
        assert "integrity" in response.json()["detail"]


def test_dataset_version_is_immutable_in_database(workspace):
    service = WorkspaceService(workspace)
    version = service.ingest(io.BytesIO(CSV), "example", "data.csv", str(uuid4()))
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        with Database(workspace).connect() as connection:
            connection.execute(
                "UPDATE dataset_versions SET digest = ? WHERE id = ?", ("0" * 64, version["id"])
            )
