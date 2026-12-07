"""Reproduce and attribute dataset contention against an installed baseline."""

import argparse
import asyncio
import hashlib
import json
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import anyio
import httpx
import uvicorn
from fastapi.testclient import TestClient
from measure_retention import windows_memory
from measure_scalability import collections, measure

from ml_workspace import profile
from ml_workspace.api import create_app
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import BlobStore, Workspace

CAP = 100 * 1024**2


def emit(**row):
    print(json.dumps(row), flush=True)


def timed(call):
    wall, cpu = time.perf_counter_ns(), time.thread_time_ns()
    result = call()
    return result, {
        "wall_ms": (time.perf_counter_ns() - wall) / 1e6,
        "thread_cpu_ms": (time.thread_time_ns() - cpu) / 1e6,
    }


def application(root, port, instrument):
    app = create_app(root, local_port=port)
    phases = []
    lag = []
    executor_wait = []
    limiter_samples = []
    active_profiles = 0

    @asynccontextmanager
    async def lifespan(_app):
        async def probe():
            while True:
                deadline = time.perf_counter() + 0.025
                await asyncio.sleep(0.025)
                lag.append(max(0, time.perf_counter() - deadline) * 1000)
                limiter = anyio.to_thread.current_default_thread_limiter().statistics()
                limiter_samples.append((limiter.borrowed_tokens, limiter.tasks_waiting))

        task = asyncio.create_task(probe())
        try:
            yield
        finally:
            task.cancel()

    if instrument:
        app.router.lifespan_context = lifespan
        original_verify = BlobStore.verify
        original_profile = profile.profile_csv
        original_run_sync = anyio.to_thread.run_sync

        async def observed_sync(func, *args, **kwargs):
            target = func
            while isinstance(target, partial):
                wrapped = target.keywords.get("function")
                target = wrapped if callable(wrapped) else target.func
            name = getattr(target, "__name__", "")
            if name not in {"dataset_profile", "list_runs", "overview"}:
                return await original_run_sync(func, *args, **kwargs)
            enqueued = time.perf_counter()

            def started(*values):
                executor_wait.append(
                    {"function": name, "ms": (time.perf_counter() - enqueued) * 1000}
                )
                return func(*values)

            return await original_run_sync(started, *args, **kwargs)

        def measured_verify(store, digest):
            result, stats = timed(lambda: original_verify(store, digest))
            phases.append(
                {"phase": "verify", "logical_bytes": store.path(digest).stat().st_size, **stats}
            )
            return result

        def measured_profile(path):
            nonlocal active_profiles
            active_profiles += 1
            try:
                result, stats = timed(lambda: original_profile(path))
                phases.append(
                    {"phase": "csv_profile", "logical_bytes": path.stat().st_size, **stats}
                )
                return result
            finally:
                active_profiles -= 1

        BlobStore.verify = measured_verify
        profile.profile_csv = measured_profile
        anyio.to_thread.run_sync = observed_sync

    @app.get("/__benchmark__/probe")
    async def probe(reset: bool = False):
        limiter = anyio.to_thread.current_default_thread_limiter().statistics()
        result = windows_memory() | {
            "lag_ms": lag[:],
            "limiter_samples": limiter_samples[:],
            "phases": phases[:],
            "executor": executor_wait[:],
            "waiting": limiter.tasks_waiting,
            "borrowed": limiter.borrowed_tokens,
            "active_profiles": active_profiles,
        }
        if reset:
            lag.clear()
            limiter_samples.clear()
            phases.clear()
            executor_wait.clear()
        return result

    if instrument:

        @app.get("/__benchmark__/digest/{version_id}")
        def digest(version_id: str):
            service = WorkspaceService(Workspace.open(root))
            service.store.verify(service.dataset_version(version_id)["digest"])
            return {"ok": True}

        @app.get("/__benchmark__/parse/{version_id}")
        def parse(version_id: str):
            service = WorkspaceService(Workspace.open(root))
            blob = service.store.path(service.dataset_version(version_id)["digest"])
            return profile.profile_csv(blob)

    return app


@contextmanager
def connection(root, port, transport, instrument):
    if transport == "inproc":
        with TestClient(
            application(root, port, instrument), base_url=f"http://127.0.0.1:{port}"
        ) as client:
            yield client
        return

    args = [
        sys.executable,
        str(Path(__file__).resolve()),
        str(root),
        "--port",
        str(port),
        "--serve",
    ]
    if instrument:
        args.append("--instrument")
    server = subprocess.Popen(args)
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", timeout=120, trust_env=False
        ) as client:
            for _ in range(200):
                try:
                    client.get("/api/v1/health").raise_for_status()
                    break
                except httpx.TransportError:
                    if server.poll() is not None:
                        raise
                    time.sleep(0.05)
            else:
                raise RuntimeError("baseline server did not start")
            yield client
    finally:
        server.terminate()
        server.wait(timeout=10)


def write_fixture(path, size, shape, damage=None):
    if shape == "wide":
        header = ",".join(f"c{i}" for i in range(256)).encode() + b"\r\n"
        row = b",".join((b'"text\nline"', b"2.5", b"", b"NaN") * 64) + b"\r\n"
    else:
        header = b"x,description,y\r\n"
        row = b"1.0,text,2.5\r\n3.0,5,4.25\r\n"
    suffix = {None: b"", "width": b"bad\n", "encoding": b"\xff"}.get(damage)
    digest = hashlib.sha256()

    def write(handle, chunk):
        handle.write(chunk)
        digest.update(chunk)

    with path.open("wb") as handle:
        write(handle, header)
        rows = (size - len(header) - len(suffix)) // len(row)
        while rows:
            count = min(rows, 1024)
            write(handle, row * count)
            rows -= count
        remainder = size - handle.tell() - len(suffix)
        if remainder and not suffix:
            # Blank field characters within a properly terminated record give exact byte counts
            # for the cap cases without introducing a row wider than the fixture declares.
            width = 256 if shape == "wide" else 3
            if remainder >= width:
                write(handle, b" " * (remainder - width) + b"," * (width - 1) + b"\n")
        write(handle, suffix)
    return {
        "sha256": digest.hexdigest(),
        "bytes": path.stat().st_size,
        "shape": shape,
        "damage": damage,
    }


def upload(client, fixture, name):
    with fixture.open("rb") as handle:
        return client.post(
            "/api/v1/dataset-versions",
            data={"name": name, "operation_id": str(uuid4())},
            files={"file": (fixture.name, handle, "text/csv")},
        )


def profile_load(client, run_endpoint, jobs, count, server_gate):
    if not jobs:
        return {"explorer": measure(lambda: client.get(run_endpoint), count), "jobs": []}
    barrier = threading.Barrier(len(jobs) + 1)

    def work(operation):
        barrier.wait(timeout=10)
        start = time.perf_counter()
        response = operation()
        return {"status": response.status_code, "ms": (time.perf_counter() - start) * 1000}

    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        pending = [pool.submit(work, operation) for operation in jobs]
        barrier.wait(timeout=10)
        if server_gate:
            for _ in range(500):
                if client.get("/__benchmark__/probe").json()["active_profiles"] >= len(jobs):
                    break
                time.sleep(0.005)
            else:
                raise RuntimeError("did not observe all profile workers")
        explorer = measure(lambda: client.get(run_endpoint), count)
    return {"explorer": explorer, "jobs": [future.result() for future in pending]}


def workload(client, workspace, temp, args):
    path = temp / "dataset.csv"
    explorer = "/api/v1/runs?limit=25"
    if args.workload == "comparison":
        items = client.get(explorer).raise_for_status().json()["items"]
        pair = {}
        for item in items:
            if item["parent_run_id"] is None and item["experiment_name"] == "wine-classification":
                pair[item["parameters"]["model"]] = item["id"]

        def compare():
            response = client.get(
                "/api/v1/comparisons/predictions",
                params={"left": pair["logistic"], "right": pair["tree"]},
            )
            response.raise_for_status()
            assert response.json()["total"] == 3
            return response

        for block in range(args.blocks):
            emit(
                workload="ordinary_comparison",
                transport=args.transport,
                block=block + 1,
                **measure(compare, args.samples),
            )
        return
    if args.workload == "discovery":
        service = WorkspaceService(Workspace.open(workspace))
        run = client.get(explorer).json()["items"][0]
        collections(client, service, service.run(run["id"]), args.samples)
        return
    if args.workload == "csv":
        for shape, size, damage in (
            ("tall", 1 << 20, None),
            ("tall", 10 << 20, None),
            ("tall", CAP, None),
            ("wide", 10 << 20, None),
            ("wide", CAP, None),
            ("tall", CAP, "width"),
            ("wide", CAP, "width"),
            ("tall", CAP, "encoding"),
        ):
            fixture = write_fixture(path, size, shape, damage)
            if size == CAP and damage is None and fixture["bytes"] != CAP:
                # The wide case may be a few bytes shy of the cap.
                assert CAP - fixture["bytes"] < 256
            before = client.get("/api/v1/dataset-versions").json()["total"]
            response, upload_time = timed(lambda: upload(client, path, "r1-scale"))
            if damage:
                after = client.get("/api/v1/dataset-versions").json()["total"]
                assert response.status_code == 422 and before == after, response.text
                temporary_files = list(workspace.rglob("upload-*"))
                assert not temporary_files
                emit(
                    fixture=fixture,
                    operation="import_rejected",
                    status=422,
                    temporary_files=[],
                    **upload_time,
                )
                continue
            version = response.raise_for_status().json()
            assert version["digest"] == fixture["sha256"]
            emit(fixture=fixture, operation="import", **upload_time)
            base = f"/api/v1/dataset-versions/{version['id']}"
            for suffix in (
                "/profile",
                "/histogram?column=" + ("x" if shape == "tall" else "c1") + "&bins=16",
            ):

                def fetch():
                    return client.get(base + suffix)

                data = fetch().raise_for_status().json()
                if "counts" in data:
                    assert sum(data["counts"]) == data["finite"]
                emit(
                    fixture=fixture,
                    operation=suffix,
                    result=data
                    if "counts" in data
                    else {"rows": data["rows"], "column_count": data["column_count"]},
                    **measure(fetch, args.samples),
                )
        return

    fixture = write_fixture(path, CAP, "tall")
    version = upload(client, path, "r1-mixed").raise_for_status().json()
    assert version["digest"] == fixture["sha256"]
    endpoint = f"/api/v1/dataset-versions/{version['id']}/profile"
    for block in range(args.blocks):
        cells = (
            ("idle", "one_profile", "two_profiles")
            if not args.instrument
            else ("idle", "digest", "parse", "one_profile", "two_profiles", "profile_and_import")
        )
        if args.cells:
            cells = tuple(args.cells)
        for cell in cells if block % 2 == 0 else tuple(reversed(cells)):
            client.get("/__benchmark__/probe?reset=true").raise_for_status()

            def get_profile():
                return client.get(endpoint)

            if cell == "one_profile":
                jobs = [get_profile]
            elif cell == "two_profiles":
                jobs = [get_profile] * 2
            elif cell in {"digest", "parse"}:
                jobs = [lambda: client.get(f"/__benchmark__/{cell}/{version['id']}")] * 2
            elif cell == "profile_and_import":
                jobs = [get_profile, lambda: upload(client, path, "r1-mixed-import")]
            else:
                jobs = []
            result = profile_load(
                client,
                explorer,
                jobs,
                args.samples,
                args.instrument and cell in {"one_profile", "two_profiles"},
            )
            assert all(job["status"] == 200 for job in result["jobs"]), result
            stats = client.get("/__benchmark__/probe?reset=true").raise_for_status().json()
            emit(
                fixture=fixture,
                transport=args.transport,
                instrumented=args.instrument,
                block=block + 1,
                cell=cell,
                diagnostics=stats,
                **result,
            )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("--port", type=int, default=18819)
    cli.add_argument("--serve", action="store_true")
    cli.add_argument("--instrument", action="store_true")
    cli.add_argument("--transport", choices=("loopback", "inproc"), default="loopback")
    cli.add_argument(
        "--workload", choices=("mixed", "csv", "discovery", "comparison"), default="mixed"
    )
    cli.add_argument("--samples", type=int, default=100)
    cli.add_argument("--blocks", type=int, default=2)
    cli.add_argument(
        "--cells",
        nargs="+",
        choices=("idle", "digest", "parse", "one_profile", "two_profiles", "profile_and_import"),
    )
    args = cli.parse_args()
    if args.serve:
        uvicorn.run(
            application(args.workspace, args.port, args.instrument),
            host="127.0.0.1",
            port=args.port,
            log_level="error",
        )
        return
    with TemporaryDirectory(prefix="mlw-r1-") as temporary:
        root = Path(temporary)
        workspace = root / "workspace"
        shutil.copytree(args.workspace, workspace, ignore=shutil.ignore_patterns(".serve.lock"))
        with connection(workspace, args.port, args.transport, args.instrument) as client:
            workload(client, workspace, root, args)


if __name__ == "__main__":
    main()
