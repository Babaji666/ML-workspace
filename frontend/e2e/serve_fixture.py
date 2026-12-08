"""Serve real Wine and Iris runs plus an incompatible split for browser tests."""

import json
import runpy
import sys
from contextvars import ContextVar
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import uvicorn
from fastapi.testclient import TestClient

from ml_workspace import Client
from ml_workspace.api import create_app
from ml_workspace.service import timestamp
from ml_workspace.storage import Workspace

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/classification/train.py"


def seed(sdk: Client, directory: Path):
    runpy.run_path(str(EXAMPLE))["train"](sdk, directory)
    baseline = sdk.list_runs(sort="oldest")["items"][0]
    # Test a changed partition with real evidence. This synthetic record is confined to this
    # fixture and is deliberately ineligible for comparison with the original baseline.
    other = sdk.create_run(baseline["dataset_version_id"], "changed-split-fixture")["id"]
    sdk.log_values(other, metrics=baseline["metrics"])
    for name in ("train.py", "manifest.json", "split.json"):
        path = directory / name
        content = sdk.artifact_bytes(baseline["id"], name)
        if name == "split.json":
            split = json.loads(content)
            split["validation"][0], split["test"][0] = split["test"][0], split["validation"][0]
            content = json.dumps(split).encode()
        path.write_bytes(content)
        sdk.log_artifact(other, path)
    sdk.finish_run(other)
    history_example = EXAMPLE.parents[1] / "learning_curve" / "train.py"
    runpy.run_path(str(history_example))["train"](sdk, directory)
    from sklearn.tree import DecisionTreeClassifier

    try:
        with sdk.tracked_run(baseline["dataset_version_id"], "failed-fit-fixture") as run_id:
            sdk.log_message(run_id, "Preparing the classifier.")
            DecisionTreeClassifier().fit([[1], [2]], [0])
    except ValueError:
        pass
    else:
        raise AssertionError("The fixture must exercise a real scikit-learn fit failure.")


if __name__ == "__main__":
    # The rerun subprocess uses this interpreter with -I. Check the exact import
    # location and source bytes before creating a test workspace or starting a server.
    import tomllib
    from importlib.metadata import version

    from ml_workspace import local_runner, reproduce
    from ml_workspace.reproduce import source_digest

    checkout = EXAMPLE.parents[2]
    expected = checkout / "src" / "ml_workspace"
    project = tomllib.loads((checkout / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    if not sys.flags.isolated or version(project["name"]) != project["version"]:
        raise SystemExit("Use isolated Python with the checkout package version.")
    for module in (local_runner, reproduce):
        imported = Path(module.__file__).resolve()
        current = expected / imported.name
        if imported != current.resolve() or source_digest(imported.read_bytes()) != source_digest(
            current.read_bytes()
        ):
            raise SystemExit(
                f"Browser worker identity mismatch: {sys.executable} imports {imported}; "
                f"expected {current}. Set MLW_TEST_PYTHON to this checkout's editable environment."
            )
    print(
        f"Browser worker: {sys.executable}, ml-workspace-local {version('ml-workspace-local')}, "
        f"source {source_digest(Path(reproduce.__file__).read_bytes())}",
        flush=True,
    )
    port = int(sys.argv[1])
    with TemporaryDirectory(prefix="mlw-browser-") as folder:
        directory = Path(folder)
        workspace = Workspace.initialize(directory / "workspace")
        app = create_app(workspace.root, local_port=port)
        # Only the disposable browser fixture accepts a request-scoped clock.
        fixed_time = ContextVar("fixture_time", default=None)

        @app.middleware("http")
        async def fixture_clock(request, call_next):
            token = fixed_time.set(request.headers.get("X-Fixture-Time"))
            try:
                return await call_next(request)
            finally:
                fixed_time.reset(token)

        with (
            TestClient(app) as http,
            Client(url=f"http://127.0.0.1:{port}", transport=httpx.MockTransport(http.send)) as sdk,
        ):
            seed(sdk, directory)
        with patch("ml_workspace.service.timestamp", lambda: fixed_time.get() or timestamp()):
            uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
