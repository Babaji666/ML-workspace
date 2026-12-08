"""Local launcher for the separate, persistent Stage 7 review workspace."""

import argparse
import hashlib
import json
import os
import signal
import sys
import threading
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import ml_workspace
from ml_workspace.cli import main


def launch():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("commit")
    parser.add_argument("--managed", action="store_true")
    options = parser.parse_args()
    root = options.root.resolve()
    review = root / ".cache" / "owner-review"
    workspace = options.workspace
    if workspace.resolve() != review / "workspace" or review.resolve() != review:
        raise SystemExit("Refusing a redirected or non-review workspace.")
    package = root / "src" / "ml_workspace"
    if Path(ml_workspace.__file__).resolve().parent != package:
        raise SystemExit("The interpreter does not import the Stage 7 checkout.")
    identity = {
        "version": version("ml-workspace-local"),
        "designation": "local development",
        "commit": options.commit,
        "pid": os.getpid(),
        "python": sys.executable,
        "package": str(package),
        "workspace": str(workspace),
        "assets": {
            path.relative_to(package / "static").as_posix(): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in sorted((package / "static").rglob("*"))
            if path.is_file()
        },
    }
    print(json.dumps(identity, indent=2), flush=True)
    active = review / "active.json"
    token = uuid4().hex
    stop_file = review / f"stop-{token}"
    finished = threading.Event()

    def watch():
        while not finished.wait(0.5):
            if stop_file.exists():
                signal.raise_signal(signal.SIGINT)
                return

    if options.managed:
        with active.open("x", encoding="utf-8") as record:
            json.dump(identity | {"token": token}, record)
        threading.Thread(target=watch, daemon=True).start()
    try:
        if not workspace.exists():
            sys.argv = ["mlw", "init", "--workspace", str(workspace)]
            main()
        sys.argv = ["mlw", "serve", "--workspace", str(workspace), "--port", "8010"]
        main()
    finally:
        finished.set()
        if options.managed:
            stop_file.unlink(missing_ok=True)
            active.unlink(missing_ok=True)


if __name__ == "__main__":
    launch()
