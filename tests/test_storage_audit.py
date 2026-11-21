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
