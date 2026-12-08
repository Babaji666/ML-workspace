from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.storage import Workspace


def test_build_without_manifest_reports_unavailable(tmp_path):
    workspace = tmp_path / "workspace"
    Workspace.initialize(workspace)
    with TestClient(create_app(workspace)) as client:
        assert client.get("/api/v1/health").json() == {"status": "ok", "api_version": "1"}
        response = client.get("/api/v1/build")
    assert response.status_code == 200
    assert response.json()["verification"] == "unavailable"
    assert response.json()["commit"] is None
    assert response.json()["workspace_schema"] == 5


def test_manifest_rejects_inconsistent_dashboard_marker(tmp_path):
    import json

    from ml_workspace.build_identity import inventory, inventory_id, verify_build

    package = tmp_path / "package"
    assets = package / "static"
    assets.mkdir(parents=True)
    (package / "api.py").write_text("# backend", encoding="utf-8")
    (assets / "frontend-input-id.txt").write_bytes(b"a" * 64 + b"\n")
    installed_version = "0.2.0rc7.dev1"
    manifest = {
        "revision": 1,
        "expected_version": installed_version,
        "designation": "development",
        "commit": "f" * 40,
        "source_capture": "clean",
        "backend_id": inventory_id(inventory(package, frontend=False)),
        "frontend_input_id": "b" * 64,
        "shipped_asset_id": inventory_id(inventory(package, frontend=True)),
    }
    manifest_path = package / "build-manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert verify_build(package, installed_version)["verification"] == "mismatch"

    manifest["frontend_input_id"] = "a" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert verify_build(package, installed_version)["verification"] == "matched"
    assert verify_build(package, "0.2.0rc6")["reasons"] == ["package_version_mismatch"]

    (assets / "lazy-chunk.js").write_text("stale", encoding="utf-8")
    (package / "api.py").write_text("# altered", encoding="utf-8")
    assert verify_build(package, installed_version)["reasons"] == [
        "backend_identity_mismatch",
        "shipped_assets_mismatch",
    ]
