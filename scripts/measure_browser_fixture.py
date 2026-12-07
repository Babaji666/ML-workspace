"""Serve a disposable baseline workspace with optional synthetic artifact metadata."""

import argparse
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from ml_workspace.api import create_app
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("port", type=int)
    cli.add_argument("extra_artifacts", type=int)
    args = cli.parse_args()
    with TemporaryDirectory(prefix="mlw-r1-browser-") as temp:
        root = Path(temp) / "copy"
        shutil.copytree(args.workspace, root, ignore=shutil.ignore_patterns(".serve.lock"))
        service = WorkspaceService(Workspace.open(root))
        with service.database.connect() as db:
            tree = db.execute(
                "SELECT run_id FROM parameters WHERE name='model' AND value_json=? "
                "ORDER BY run_id LIMIT 1",
                ('"tree"',),
            ).fetchone()[0]
            model = db.execute(
                "SELECT digest FROM artifacts WHERE run_id=? AND name='model.pkl'", (tree,)
            ).fetchone()[0]
            db.executemany(
                "INSERT INTO artifacts VALUES (?, ?, ?)",
                [(tree, f"r1-metadata-{i:05d}.txt", model) for i in range(args.extra_artifacts)],
            )
        app = create_app(root, local_port=args.port)
        server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="error")
        )

        @app.get("/__benchmark__/run")
        def run_id():
            return {"tree": tree}

        @app.post("/__benchmark__/stop")
        async def stop():
            server.should_exit = True
            return {"stopping": True}

        server.run()


if __name__ == "__main__":
    main()
