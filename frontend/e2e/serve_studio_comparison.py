"""Serve the installed candidate with synthetic Studio evidence."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

import uvicorn

from ml_workspace.api import create_app

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_studio_comparison import seed_pair  # noqa: E402

if __name__ == "__main__":
    with TemporaryDirectory(prefix="mlw-studio-compare-") as directory:
        workspace, _, record, _ = seed_pair(Path(directory), ("01", "réussi"))
        record(operation=UUID(hex="a" * 32))
        record(True, operation=UUID(hex="b" * 32))
        port = int(sys.argv[1])
        uvicorn.run(create_app(workspace.root, local_port=port), host="127.0.0.1", port=port)
