"""Small command-line entry points for the first working flow."""

import argparse
import json
import os
import signal
import socket
from pathlib import Path

import httpx

from ml_workspace.errors import WorkspaceError
from ml_workspace.sdk import Client, StorageIntegrityError, WorkspaceAPIError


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
    message = commands.add_parser(
        "log-message", help="Append a timestamped message to a running experiment"
    )
    message.add_argument("run_id")
    message.add_argument("message")
    message.add_argument("--level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default="INFO")
    message.add_argument("--event-id", help="Reuse this UUID on retry")
    logs = commands.add_parser("show-logs", help="Read one chronological page of saved messages")
    logs.add_argument("run_id")
    logs.add_argument("--after", type=int, default=0)
    logs.add_argument("--limit", type=int, default=50)
    finish = commands.add_parser("finish-run")
    finish.add_argument("run_id")
    finish.add_argument("--status", choices=["COMPLETED", "FAILED"], default="COMPLETED")
    finish.add_argument("--error-message", help="Save the cause together with FAILED status")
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
    except StorageIntegrityError as error:
        print(json.dumps(error.report, indent=2))
        parser.exit(1)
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
        from uvicorn.config import STARTUP_FAILURE

        from ml_workspace.api import create_app
        from ml_workspace.storage import Workspace
        from ml_workspace.workspace_lock import serve_lock

        host = "127.0.0.1"
        listener = socket.socket()
        try:
            if os.name != "nt":
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                listener.bind((host, args.port))
                listener.listen()
            except OSError:
                raise SystemExit(
                    f"Port {args.port} is already in use. Start with --port <another number>."
                ) from None

            # Keep the listener open so another process cannot take the port during startup.
            port = listener.getsockname()[1]
            workspace = Workspace.open(args.workspace)
            with serve_lock(workspace.root):
                app = create_app(workspace.root, local_port=port)
                server = uvicorn.Server(
                    uvicorn.Config(app, host=host, port=port, proxy_headers=False)
                )
                print(f"Open the dashboard at http://{host}:{port}/", flush=True)
                # Uvicorn restores and replays the console signal after graceful shutdown.
                ctrl_break = getattr(signal, "SIGBREAK", None)
                previous_break_handler = None
                if ctrl_break is not None:
                    previous_break_handler = signal.signal(ctrl_break, signal.default_int_handler)
                try:
                    server.run(sockets=[listener])
                except KeyboardInterrupt:
                    return None
                finally:
                    if ctrl_break is not None and previous_break_handler is not None:
                        signal.signal(ctrl_break, previous_break_handler)
                if not server.started:
                    raise SystemExit(STARTUP_FAILURE)
        finally:
            listener.close()
        return None
    with Client(args.url) as client:
        if args.command == "ingest":
            return client.ingest_csv(args.path, args.name, operation_id=args.operation_id)
        if args.command == "start-run":
            return client.create_run(args.dataset_version, args.experiment)
        if args.command == "log":
            return client.log_values(args.run_id, parameters=args.parameters, metrics=args.metrics)
        if args.command == "log-message":
            return client.log_message(
                args.run_id, args.message, level=args.level, event_id=args.event_id
            )
        if args.command == "show-logs":
            return client.run_logs(args.run_id, after=args.after, limit=args.limit)
        if args.command == "finish-run":
            return client.finish_run(args.run_id, args.status, error_message=args.error_message)
        if args.command == "show-run":
            return client.get_run(args.run_id)
        if args.command == "compare":
            return client.compare_runs(args.left, args.right)
        if args.command == "rerun":
            return client.rerun(args.run_id)
        return client.check_storage()
