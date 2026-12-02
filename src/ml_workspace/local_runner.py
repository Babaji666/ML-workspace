"""Run the installed Wine recipe in a separate local Python interpreter."""

import json
import logging
import subprocess
import sys
from threading import Lock

from fastapi import HTTPException

from ml_workspace.errors import WorkspaceError
from ml_workspace.reproduce import rerun
from ml_workspace.sdk import Client, WorkspaceAPIError

logger = logging.getLogger(__name__)


class LocalRunner:
    def __init__(self, port: int | None):
        self.port = port
        self._active = Lock()

    def repeat(self, run_id: str, *, operation_id: str | None = None) -> dict:
        if not self.port:
            raise HTTPException(503, "Start the dashboard with mlw serve to enable local reruns.")
        if not self._active.acquire(blocking=False):
            raise HTTPException(409, "A browser rerun is in progress. Try again after it finishes.")
        try:
            # The caller supplies only an existing run ID. Neither artifact contents nor the
            # incoming Host header can select an executable, script, or network destination.
            command = [
                sys.executable,
                "-I",
                "-m",
                "ml_workspace.local_runner",
                str(self.port),
                run_id,
            ]
            if operation_id is not None:
                command.append(operation_id)
            result = subprocess.run(
                command,
                capture_output=True,
                encoding="utf-8",
                timeout=180,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise HTTPException(
                504, "The local runner timed out. Inspect the parent's reruns before trying again."
            ) from error
        except OSError as error:
            logger.exception("Could not start the local Wine runner")
            raise HTTPException(503, "The local Python runner could not start.") from error
        finally:
            self._active.release()
        if result.returncode:
            logger.error("Local Wine runner exited with code %s", result.returncode)
            raise HTTPException(
                500, "The local runner stopped. Inspect the parent run for attempts."
            )
        try:
            payload = json.loads(result.stdout)
        except ValueError as error:
            raise HTTPException(500, "The local runner returned an unreadable report.") from error
        if "detail" in payload:
            raise HTTPException(payload["status"], payload["detail"])
        return payload


def _worker(port: int, run_id: str, operation_id: str | None = None) -> dict:
    with Client(f"http://127.0.0.1:{port}") as client:
        try:
            return rerun(client, run_id, operation_id=operation_id)
        except (WorkspaceError, WorkspaceAPIError) as error:
            return {"status": error.status_code, "detail": str(error)}


if __name__ == "__main__":
    print(json.dumps(_worker(int(sys.argv[1]), *sys.argv[2:])))
