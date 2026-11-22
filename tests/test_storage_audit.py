"""Exercise cumulative damage on a copy and verify that inspection is read-only."""

import hashlib
import io
import shutil
from uuid import uuid4

from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.database import Database
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import BlobStore, Workspace


def inventory(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_storage_check_reports_each_outstanding_fault(tmp_path):
    original = Workspace.initialize(tmp_path / "original")
    Database(original).migrate()
    service = WorkspaceService(original)
    versions = [
        service.ingest(io.BytesIO(data), "example", "audit.csv", str(uuid4()))
        for data in (b"a\n1\n", b"a\n2\n")
    ]
    original_files = inventory(original.root)
    copy = Workspace.open(shutil.copytree(original.root, tmp_path / "copy"))
    store = BlobStore(copy)
    missing, damaged = [version["digest"] for version in versions]
    extra = b"unreferenced"
    orphan = hashlib.sha256(extra).hexdigest()
    reports = []
    with TestClient(create_app(copy.root)) as api:
        for stage in ("missing", "tampered", "orphan"):
            if stage == "missing":
                store.path(missing).unlink()
            elif stage == "tampered":
                store.path(damaged).write_bytes(b"a")
            else:
                store.path(orphan).parent.mkdir(exist_ok=True)
                store.path(orphan).write_bytes(extra)
            before = inventory(copy.root)
            reports.append(api.get("/api/v1/storage/check").json())
            assert inventory(copy.root) == before
    assert inventory(original.root) == original_files
    missing_message = f"Stored content is missing for {missing}"
    damaged_message = f"Stored content failed its integrity check for {damaged}"
    assert missing_message in str(reports[0])
    assert all(missing_message in str(r) and damaged_message in str(r) for r in reports[1:]), (
        reports
    )
    assert orphan in reports[2]["orphan_blobs"]


def test_scan_contract_and_read_only_inventory(tmp_path):
    workspace = Workspace.initialize(tmp_path)
    Database(workspace).migrate()
    store = BlobStore(workspace)
    service = WorkspaceService(workspace)
    with TestClient(create_app(tmp_path)) as api:
        route = "/api/v1/storage/check"
        schemas = api.get("/openapi.json").json()["paths"][route]["get"]["responses"]

        def schema(code):
            return schemas[code]["content"]["application/json"]["schema"]

        assert schema("200") == schema("409")
        assert "500" in schemas
        ids = [
            service.ingest(io.BytesIO(f"x\n{i}\n".encode()), "d", "x.csv", str(uuid4()))["digest"]
            for i in range(5)
        ]
        assert api.get(route).json()["status"] == "healthy"
        temps = ["blobs/upload-a", "blobs/upload-z"]
        for name in reversed(temps):
            (workspace.root / name).write_bytes(b"pending")
        extras = sorted(store.put(io.BytesIO(data))[0] for data in (b"z", b"a"))
        warning = api.get(route)
        assert warning.status_code == 200
        assert warning.json()["status"] == "warnings"
        for digest in ids[:2]:
            store.path(digest).unlink()
        for digest in ids[2:4]:
            store.path(digest).write_bytes(b"damaged")
        before = inventory(tmp_path)
        result = api.get(route)
        assert result.status_code == 409
        report = result.json()
        assert report["status"] == "faults"
        assert report["verified_blobs"] == 1
        assert report["counts"] == dict(missing=2, damaged=2, unreferenced=2, temporary=2)
        assert [item["digest"] for item in report["missing_blobs"]] == sorted(ids[:2])
        assert [item["digest"] for item in report["damaged_blobs"]] == sorted(ids[2:4])
        assert report["temporary_files"] == temps
        assert report["orphan_blobs"] == extras
        assert inventory(tmp_path) == before
        workspace.database.unlink()
        assert api.get(route).status_code == 500
        assert not workspace.database.exists()
