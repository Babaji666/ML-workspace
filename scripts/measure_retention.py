"""Windows loopback soak on a disposable copy of an installed baseline workspace."""

import argparse
import ctypes
import gc
import hashlib
import json
import shutil
import socket
import subprocess
import sys
import time
import tracemalloc
from ctypes import wintypes
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import anyio
import httpx
import uvicorn

from ml_workspace import profile
from ml_workspace.api import create_app


class Memory(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
        (name, ctypes.c_size_t)
        for name in (
            "peak_rss",
            "rss",
            "peak_paged",
            "paged",
            "peak_nonpaged",
            "nonpaged",
            "commit",
            "peak_commit",
            "private_bytes",
        )
    ]


def windows_memory():
    info = Memory()
    info.cb = ctypes.sizeof(info)
    process = ctypes.c_void_p(-1)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(process, ctypes.byref(info), info.cb)
    handles = wintypes.DWORD()
    assert ctypes.windll.kernel32.GetProcessHandleCount(process, ctypes.byref(handles))
    return {name: getattr(info, name) for name in ("rss", "peak_rss", "private_bytes")} | {
        "handles": handles.value
    }


def serve(root, port):
    app = create_app(root, local_port=port)
    starts = ends = 0
    original = profile.profile_csv

    def observed(path):
        nonlocal starts, ends
        starts += 1
        try:
            return original(path)
        finally:
            ends += 1

    profile.profile_csv = observed
    tracemalloc.start()

    @app.get("/__benchmark__/soak")
    async def sample(collect: bool = False):
        if collect:
            gc.collect()
        limiter = anyio.to_thread.current_default_thread_limiter().statistics()
        return windows_memory() | {
            "python_live_bytes": tracemalloc.get_traced_memory()[0],
            "python_peak_bytes": tracemalloc.get_traced_memory()[1],
            "python_threads": python_thread_count(),
            "queued": limiter.tasks_waiting,
            "busy_threads": limiter.borrowed_tokens,
            "profiles_started": starts,
            "profiles_ended": ends,
            "temporary_files": sorted(
                p.relative_to(root).as_posix()
                for p in root.rglob("*")
                if p.is_file() and "upload-" in p.name
            ),
        }

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="error")


def python_thread_count():
    import threading

    return threading.active_count()


def wait_for_status(client):
    for _ in range(200):
        try:
            return client.get("/__benchmark__/soak").raise_for_status().json()
        except httpx.TransportError:
            time.sleep(0.05)
    raise RuntimeError("baseline server did not start")


def request_upload(client, source, name):
    return client.post(
        "/api/v1/dataset-versions",
        data={"name": name, "operation_id": str(uuid4())},
        files={"file": (name + ".csv", source, "text/csv")},
    )


def soak(client, root, port, minutes, cycles):
    fixture = root / "soak.csv"
    fixture.write_bytes(b"x,kind,z\n" + b"1.0,text,3.0\n2.0,5.0,4.0\n" * 44000)
    with fixture.open("rb") as handle:
        version = request_upload(client, handle, "soak").raise_for_status().json()
    print(
        json.dumps(
            {
                "event": "fixture",
                "sha256": hashlib.sha256(fixture.read_bytes()).hexdigest(),
                "bytes": fixture.stat().st_size,
                "server_instrumentation": "tracemalloc",
            }
        ),
        flush=True,
    )
    path = f"/api/v1/dataset-versions/{version['id']}/profile"
    tree = next(
        item
        for item in client.get("/api/v1/runs").json()["items"]
        if item["parameters"].get("model") == "tree"
    )
    prediction = f"/api/v1/runs/{tree['id']}/playground"
    metadata = client.get(prediction).raise_for_status().json()
    payload = {
        "features": {entry["name"]: entry["training_min"] for entry in metadata["features"]},
        "expected_model_digest": metadata["model_digest"],
        "expected_evaluator_revision": metadata["evaluator_revision"],
    }
    start = time.monotonic()
    cycle = 0
    while cycle < cycles or time.monotonic() - start < 60 * minutes:
        began = time.monotonic()
        client.get(path).raise_for_status()
        client.post(prediction + "/predict", json=payload).raise_for_status()
        failure = request_upload(client, b"x,y\n1,2\n3\n", "malformed-soak")
        assert failure.status_code == 422, failure.text
        previous = client.get("/__benchmark__/soak").json()["profiles_started"]
        with socket.create_connection(("127.0.0.1", port)) as connection:
            connection.sendall(
                f"GET {path} HTTP/1.1\r\nHost: localhost:{port}\r\n"
                "Connection: close\r\n\r\n".encode()
            )
            for _ in range(100):
                active = client.get("/__benchmark__/soak").raise_for_status().json()
                if active["profiles_started"] > previous:
                    assert active["profiles_ended"] < active["profiles_started"]
                    break
                time.sleep(0.005)
            else:
                raise RuntimeError("disconnected profile never started")
        time.sleep(3)
        state = client.get("/__benchmark__/soak?collect=true").raise_for_status().json()
        for _ in range(40):
            if state["profiles_started"] == state["profiles_ended"]:
                break
            time.sleep(0.25)
            state = client.get("/__benchmark__/soak?collect=true").raise_for_status().json()
        assert state["profiles_started"] == state["profiles_ended"]
        assert state["queued"] == state["busy_threads"] == 0
        assert not state["temporary_files"]
        cycle += 1
        print(
            json.dumps(
                {
                    "event": "idle",
                    "cycle": cycle,
                    "elapsed_s": time.monotonic() - start,
                    "invalid_status": failure.status_code,
                    **state,
                }
            ),
            flush=True,
        )
        next_cycle = began + 60 * minutes / cycles
        if cycle < cycles or time.monotonic() - start < 60 * minutes:
            time.sleep(max(0, next_cycle - time.monotonic()))
    print(
        json.dumps({"event": "complete", "cycles": cycle, "elapsed_s": time.monotonic() - start}),
        flush=True,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("--port", type=int, default=18817)
    cli.add_argument("--minutes", type=int, default=30)
    cli.add_argument("--cycles", type=int, default=20)
    cli.add_argument("--serve", action="store_true")
    args = cli.parse_args()
    if args.serve:
        serve(args.workspace, args.port)
        return
    with TemporaryDirectory(prefix="mlw-r1-soak-") as temporary:
        root = Path(temporary)
        workspace = root / "workspace"
        shutil.copytree(args.workspace, workspace, ignore=shutil.ignore_patterns(".serve.lock"))
        child = subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                str(workspace),
                "--serve",
                "--port",
                str(args.port),
            ]
        )
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{args.port}", timeout=60, trust_env=False
            ) as client:
                wait_for_status(client)
                soak(client, root, args.port, args.minutes, args.cycles)
        finally:
            child.terminate()
            child.wait(timeout=10)


if __name__ == "__main__":
    main()
