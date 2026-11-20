"""Small command-line entry points for the first working flow."""

import argparse
import json
from pathlib import Path

import httpx

from ml_workspace.errors import WorkspaceError
from ml_workspace.sdk import Client, WorkspaceAPIError


def main() -> None:
    parser = argparse.ArgumentParser(prog="mlw", description="Local ML Workspace")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    commands = parser.add_subparsers(dest="command", required=True)
    initialize = commands.add_parser("init", help="Create a workspace")
    initialize.add_argument("--workspace", type=Path, default=Path(".ml-workspace"))
    serve = commands.add_parser("serve", help="Start the local API")
    serve.add_argument("--workspace", type=Path, default=Path(".ml-workspace"))
    serve.add_argument("--port", type=int, default=8000)
    ingest = commands.add_parser("ingest", help="Save an immutable CSV snapshot")
    ingest.add_argument("path", type=Path)
    ingest.add_argument("--name", required=True)
    ingest.add_argument("--operation-id", help="Reuse a UUID when retrying the same import")
    start = commands.add_parser("start-run")
    start.add_argument("--dataset-version", required=True)
    start.add_argument("--experiment", default="default")
    values = commands.add_parser("log")
    values.add_argument("run_id")
    values.add_argument("--parameters", type=json.loads, default={})
    values.add_argument("--metrics", type=json.loads, default={})
    finish = commands.add_parser("finish-run")
    finish.add_argument("run_id")
    finish.add_argument("--status", choices=["COMPLETED", "FAILED"], default="COMPLETED")
    show = commands.add_parser("show-run")
    show.add_argument("run_id")
    commands.add_parser("check-storage")
    compare = commands.add_parser("compare", help="Compare two recorded validation results")
    compare.add_argument("left")
    compare.add_argument("right")
    repeat = commands.add_parser("rerun", help="Retrain a supported Wine run locally")
    repeat.add_argument("run_id")
    args = parser.parse_args()
    try:
        result = execute(args)
    except (WorkspaceError, WorkspaceAPIError, OSError, httpx.HTTPError) as error:
        parser.exit(1, f"Error: {error}\n")
    if result is not None:
        print(json.dumps(result, indent=2))


def execute(args) -> dict | None:
    if args.command == "init":
        from ml_workspace.database import Database
        from ml_workspace.storage import Workspace

        workspace = Workspace.initialize(args.workspace)
        Database(workspace).migrate()
        return {"workspace": str(workspace.root)}
    if args.command == "serve":
        import uvicorn

        from ml_workspace.api import create_app

        app = create_app(args.workspace, local_port=args.port)
        print(f"Open the dashboard at http://127.0.0.1:{args.port}/", flush=True)
        uvicorn.run(app, host="127.0.0.1", port=args.port)
        return None
    with Client(args.url) as client:
        if args.command == "ingest":
            return client.ingest_csv(args.path, args.name, operation_id=args.operation_id)
        if args.command == "start-run":
            return client.create_run(args.dataset_version, args.experiment)
        if args.command == "log":
            return client.log_values(args.run_id, parameters=args.parameters, metrics=args.metrics)
        if args.command == "finish-run":
            return client.finish_run(args.run_id, args.status)
        if args.command == "show-run":
            return client.get_run(args.run_id)
        if args.command == "compare":
            return client.compare_runs(args.left, args.right)
        if args.command == "rerun":
            return client.rerun(args.run_id)
        return client.check_storage()
