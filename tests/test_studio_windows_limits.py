"""Windows enforcement probes for the Training Studio supervisor."""

import ctypes
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from test_training_studio import dataset, wait_for_job

from ml_workspace import studio
from ml_workspace.api import create_app
from ml_workspace.profile_worker import _worker_job
from ml_workspace.storage import Workspace
from ml_workspace.studio_recipes import MEMORY

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows Job Object checks")


def launch(code):
    return subprocess.Popen(
        [sys._base_executable, "-u", "-c", code],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def worker_handle(process):
    # Popen owns this process handle for the lifetime of the supervisor probe.
    return SimpleNamespace(sentinel=int(process._handle))


def test_os_refuses_commit_above_studio_memory_limit():
    code = (
        "import ctypes, sys; sys.stdin.read(); "
        "allocate = ctypes.windll.kernel32.VirtualAlloc; "
        "allocate.restype = ctypes.c_void_p; "
        "print(int(bool(allocate(None, 512 * 1024 * 1024, 0x3000, 4))))"
    )
    with launch(code) as process:
        with _worker_job(worker_handle(process), MEMORY, single_process=True):
            output, errors = process.communicate(timeout=10)
        assert (process.returncode, output.strip(), errors) == (0, b"0", b"")


def sleeping_worker(connection, ready, *_):
    with connection:
        if ready.wait(5):
            time.sleep(60)


def test_supervisor_enforces_deadline_and_releases_slot(workspace_root, monkeypatch):
    monkeypatch.setattr(studio, "worker", sleeping_worker)
    monkeypatch.setattr(studio, "DEADLINE", 1.5)
    with TestClient(
        create_app(workspace_root, local_port=8011), base_url="http://localhost:8011"
    ) as client:
        version = dataset(client, "deadline", b"x,y\n" + b"0,no\n1,yes\n" * 30)
        for _ in range(2):
            operation = str(uuid4())
            config = {
                "operation_id": operation,
                "dataset_version_id": version,
                "experiment": "Deadline",
                "recipe": "decision-tree",
                "target": "y",
                "features": ["x"],
                "seed": 0,
            }
            assert client.post("/api/v1/studio/jobs", json=config).status_code == 202
            result = wait_for_job(client, operation)
            assert result["phase"] == "failed"
            assert result["detail"] == "Training exceeded its time budget."
            assert client.get(f"/api/v1/studio/jobs/{operation}/evaluation").status_code == 409


@pytest.fixture
def workspace_root(tmp_path):
    return Workspace.initialize(tmp_path / "workspace").root


def test_studio_job_reaps_worker_when_supervisor_exits_abruptly(tmp_path):
    pid_file = tmp_path / "child"
    with subprocess.Popen(
        [sys.executable, str(Path(__file__)), str(pid_file)], stdin=subprocess.PIPE
    ) as parent:
        try:
            for _ in range(200):
                if pid_file.exists() and pid_file.read_text():
                    break
                assert parent.poll() is None
                time.sleep(0.025)
            pid = int(pid_file.read_text())
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.OpenProcess.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
            kernel.OpenProcess.restype = ctypes.c_void_p
            kernel.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
            kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
            handle = kernel.OpenProcess(0x00100000 | 0x0001, False, pid)
            assert handle
            try:
                assert kernel.WaitForSingleObject(handle, 0) == 258
                parent.communicate(b"exit", timeout=5)
                assert parent.returncode == 17
                assert kernel.WaitForSingleObject(handle, 5000) == 0
            finally:
                kernel.TerminateProcess.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
                if kernel.WaitForSingleObject(handle, 0) == 258:
                    kernel.TerminateProcess(handle, 18)
                kernel.CloseHandle(handle)
        finally:
            if parent.poll() is None:
                parent.kill()


if __name__ == "__main__":
    child = launch("import time; time.sleep(15)")
    with _worker_job(worker_handle(child), MEMORY, single_process=True):
        Path(sys.argv[1]).write_text(str(child.pid))
        sys.stdin.read()
        os._exit(17)
