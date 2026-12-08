"""Export a clean Stage 7 checkpoint and record its packaged build identity."""

import argparse
import hashlib
import json
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

FRONTEND_FILES = (
    "index.html",
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "vite.config.js",
)


def git(root: Path, *arguments: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *arguments], text=True).strip()


def frontend_identity(frontend: Path) -> str:
    inventory = [(frontend / name) for name in FRONTEND_FILES]
    inventory.extend(
        file
        for directory in ("src", "public")
        for file in (frontend / directory).rglob("*")
        if file.is_file()
    )
    entries = sorted(
        (path.relative_to(frontend).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest())
        for path in inventory
    )
    encoded = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def write_manifest(source: Path, commit: str) -> None:
    sys.path.insert(0, str(source / "src"))
    from ml_workspace.build_identity import BuildManifest, inventory, inventory_id

    package = source / "src" / "ml_workspace"
    marker = (package / "static" / "frontend-input-id.txt").read_bytes()
    frontend_id = frontend_identity(source / "frontend")
    if marker != (frontend_id + "\n").encode("ascii"):
        raise ValueError("The compiled dashboard marker differs from the exported frontend inputs.")
    version = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    manifest = BuildManifest(
        revision=1,
        expected_version=version,
        designation="development",
        commit=commit,
        source_capture="clean",
        backend_id=inventory_id(inventory(package, frontend=False)),
        frontend_input_id=frontend_id,
        shipped_asset_id=inventory_id(inventory(package, frontend=True)),
    )
    with (package / "build-manifest.json").open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(manifest.model_dump_json(indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    source = options.source.resolve(strict=True)
    output = options.output.resolve()
    if git(source, "branch", "--show-current") != "development/stage-7":
        raise SystemExit("Use the development/stage-7 checkout.")
    if git(source, "status", "--porcelain", "--untracked-files=all"):
        raise SystemExit("The source checkout must be clean.")
    commit = git(source, "rev-parse", "HEAD")
    output.mkdir()
    archive = output / "source.zip"
    git(source, "archive", "--format=zip", f"--output={archive}", commit)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(output / "source")
    write_manifest(output / "source", commit)


if __name__ == "__main__":
    main()
