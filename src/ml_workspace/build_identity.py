"""Verify packaged build provenance once, when the API starts."""

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

MANIFEST = "build-manifest.json"


class BuildManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    revision: Literal[1]
    expected_version: str
    designation: Literal["development", "release"]
    commit: str
    source_capture: Literal["clean", "dirty"]
    backend_id: str
    frontend_input_id: str
    shipped_asset_id: str

    @field_validator("commit", "backend_id", "frontend_input_id", "shipped_asset_id")
    @classmethod
    def check_digest(cls, value, info):
        length = 40 if info.field_name == "commit" else 64
        if len(value) != length or any(char not in "0123456789abcdef" for char in value):
            raise ValueError("Invalid build identifier")
        return value


def inventory(root: Path, *, frontend: bool) -> dict[str, str]:
    """Hash regular shipped inputs using package-relative POSIX paths."""
    paths = sorted(root.rglob("*"), key=lambda path: path.relative_to(root).as_posix())
    entries = {}
    for path in paths:
        relative = path.relative_to(root)
        if frontend:
            included = relative.parts[0] == "static"
        else:
            included = relative.parts[0] != "static" and path.suffix in {".py", ".sql"}
        if included and path.is_file():
            with path.open("rb") as stream:
                entries[relative.as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return entries


def inventory_id(entries: dict[str, str]) -> str:
    encoded = json.dumps(entries, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


def verify_build(root: Path, installed_version: str) -> dict:
    response = {
        "revision": 1,
        "installed_version": installed_version,
        "expected_version": None,
        "designation": None,
        "commit": None,
        "source_capture": None,
        "backend_id": None,
        "frontend_input_id": None,
        "shipped_asset_id": None,
        "verification": "unavailable",
        "reasons": [],
    }
    try:
        with (root / MANIFEST).open("rb") as stream:
            raw = stream.read(4097)
        if len(raw) > 4096:
            raise ValueError("Build manifest exceeds its size limit")
        manifest = BuildManifest.model_validate_json(raw)
    except FileNotFoundError:
        return response | {"reasons": ["manifest_missing"]}
    except (OSError, ValueError):
        return response | {"reasons": ["manifest_invalid"]}

    response.update(manifest.model_dump())
    reasons = []
    if installed_version != manifest.expected_version:
        reasons.append("package_version_mismatch")
    try:
        if inventory_id(inventory(root, frontend=False)) != manifest.backend_id:
            reasons.append("backend_identity_mismatch")
        if inventory_id(inventory(root, frontend=True)) != manifest.shipped_asset_id:
            reasons.append("shipped_assets_mismatch")
        with (root / "static" / "frontend-input-id.txt").open("rb") as marker:
            if marker.read(66) != (manifest.frontend_input_id + "\n").encode("ascii"):
                reasons.append("frontend_input_mismatch")
    except OSError:
        reasons.append("build_files_unavailable")
    return response | {"verification": "mismatch" if reasons else "matched", "reasons": reasons}
