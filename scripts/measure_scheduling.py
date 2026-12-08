"""Disposable Windows/loopback scheduling comparison for Stage 7.4e R2.5a."""

import argparse
import asyncio
import hashlib
import json
import multiprocessing
import os
import shutil
import socket
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import anyio
import httpx
import uvicorn
from measure_attribution import CAP, emit, upload, write_fixture
from measure_retention import windows_memory

from ml_workspace import profile
from ml_workspace.api import create_app
from ml_workspace.errors import IntegrityFailure
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import BlobStore, Workspace

POLICIES = ("current", "admission", "thread", "process")
RESULT_CAP = 1024 * 1024
PORT = 18842
EXPLORER = "/api/v1/runs?limit=25"


def result_bytes(result):
    return json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def process_worker(root, version, digest, job):
    cpu = time.thread_time()
    start = time.perf_counter()
    store = BlobStore(Workspace(Path(root)))
    try:
        store.verify(digest)
        data = result_bytes(profile.profile_csv(store.path(digest)))
        if len(data) > RESULT_CAP:
            raise IntegrityFailure("Prototype result exceeds the bound.")
        return (
            job,
            version,
            digest,
            data,
            os.getpid(),
            start,
            time.perf_counter(),
            time.thread_time() - cpu,
            windows_memory(),
        )
    except (IntegrityFailure, OSError, ValueError) as exc:
        return (
            job,
            version,
            digest,
            exc,
            os.getpid(),
            start,
            time.perf_counter(),
            time.thread_time() - cpu,
            windows_memory(),
        )


def serve(root, mode):
    counters = []
    lag = []
    resources = []
    active = set()
    next_id = 0
    tokens = asyncio.Semaphore(1 if mode == "admission" else 2)
    admitted = 0
    original_sync = anyio.to_thread.run_sync
    service = WorkspaceService(Workspace.open(root))
    executor = {
        "thread": lambda: ThreadPoolExecutor(max_workers=2),
        "process": lambda: ProcessPoolExecutor(
            max_workers=2, mp_context=multiprocessing.get_context("spawn")
        ),
    }.get(mode, lambda: None)()

    @asynccontextmanager
    async def lifespan(_app):
        async def observe():
            while True:
                deadline = time.perf_counter() + 0.025
                await asyncio.sleep(0.025)
                if (root / ".r25-stop").exists():
                    server.should_exit = True
                lag.append(max(0, (time.perf_counter() - deadline) * 1000))
                limiter = anyio.to_thread.current_default_thread_limiter().statistics()
                resources.append(
                    (
                        time.perf_counter(),
                        len(active),
                        admitted,
                        limiter.borrowed_tokens,
                        limiter.tasks_waiting,
                    )
                )

        sampler = asyncio.create_task(observe())
        try:
            yield
        finally:
            sampler.cancel()
            if executor is not None:
                children = tuple(getattr(executor, "_processes", {}) or {})
                executor.shutdown(wait=True, cancel_futures=True)
                remaining = set(child.pid for child in multiprocessing.active_children())
                emit(
                    event="executor_shutdown",
                    mode=mode,
                    prior_child_pids=children,
                    live_child_pids=sorted(remaining),
                    active=list(active),
                )

    app = create_app(root, local_port=PORT)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="error"))
    app.router.lifespan_context = lifespan

    async def dispatch(func, *args, **kwargs):
        nonlocal admitted, next_id
        wrapped = func
        while isinstance(wrapped, partial):
            wrapped = wrapped.keywords.get("function", wrapped.func)
        if getattr(wrapped, "__name__", "") != "dataset_profile":
            return await original_sync(func, *args, **kwargs)
        version = func.keywords["arguments"]["version_id"]
        next_id += 1
        job = next_id
        queued = time.perf_counter()
        if mode != "current" and admitted >= 2:
            counters.append({"job": job, "version": version, "status": "rejected"})
            from fastapi import HTTPException

            raise HTTPException(503, "Experimental admission limit reached.")
        admitted += 1
        counters.append({"job": job, "version": version, "queued": queued, "status": "admitted"})

        def measured():
            cpu = time.thread_time()
            start = time.perf_counter()
            counters.append({"job": job, "started": start, "pid": os.getpid()})
            try:
                return func(*args)
            finally:
                counters.append(
                    {
                        "job": job,
                        "worker_end": time.perf_counter(),
                        "worker_cpu_s": time.thread_time() - cpu,
                    }
                )

        async def execute():
            if mode in {"current", "admission"}:
                return await original_sync(measured)
            loop = asyncio.get_running_loop()
            if mode == "thread":
                return await loop.run_in_executor(executor, measured)
            digest = (await original_sync(service.dataset_version, version))["digest"]
            identity = await loop.run_in_executor(
                executor, process_worker, str(root), version, digest, job
            )
            received_job, received_version, received_digest, data, pid, start, end, cpu, memory = (
                identity
            )
            counters.extend(
                [
                    {"job": job, "started": start, "pid": pid},
                    {"job": job, "worker_end": end, "worker_cpu_s": cpu, "worker_memory": memory},
                ]
            )
            if (received_job, received_version, received_digest) != (job, version, digest):
                raise IntegrityFailure("Prototype response identity mismatch.")
            if isinstance(data, Exception):
                raise data
            return json.loads(data)

        async def protected():
            nonlocal admitted
            try:
                if mode == "current":
                    return await run_work()
                async with tokens:
                    return await run_work()
            finally:
                admitted -= 1

        async def run_work():
            active.add(job)
            outcome = "failed"
            try:
                result = await execute()
                outcome = "complete"
                return result
            finally:
                counters.append({"job": job, "finished": time.perf_counter(), "status": outcome})
                active.remove(job)

        return await asyncio.shield(asyncio.create_task(protected()))

    anyio.to_thread.run_sync = dispatch

    @app.get("/__r25/status")
    async def status(reset: bool = False):
        data = dict(
            events=counters[:],
            lag=lag[:],
            usage=resources[:],
            cpu=time.process_time(),
            memory=windows_memory(),
            active=len(active),
            admitted=admitted,
            staged=len(list(root.rglob("upload-*"))),
        )
        if reset:
            if admitted:
                raise RuntimeError("Reset while workers are active.")
            counters.clear()
            lag.clear()
            resources.clear()
        return data

    server.run()


@contextmanager
def running(root, mode, server_log):
    import sys

    with server_log.open("w", encoding="utf-8") as log:
        cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            str(root),
            "--policy",
            mode,
            "--serve",
        ]
        server = subprocess.Popen(cmd, stdout=log, stderr=log)
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{PORT}", trust_env=False, timeout=180
            ) as client:
                for _ in range(120):
                    try:
                        client.get("/api/v1/health").raise_for_status()
                        break
                    except httpx.TransportError:
                        if server.poll() is not None:
                            raise RuntimeError(f"Server failed; see {server_log}")
                        time.sleep(0.075)
                else:
                    raise RuntimeError("Startup deadline expired.")
                yield client
        finally:
            if server.poll() is None and os.name == "nt":
                # Cooperative shutdown through a loopback-only internal command is handled
                # by the separate command watcher below.
                (root / ".r25-stop").touch()
                try:
                    server.wait(15)
                except subprocess.TimeoutExpired:
                    server.terminate()
                    server.wait(8)
                    raise RuntimeError("Server did not shut down cooperatively.")
            elif server.poll() is None:
                server.terminate()
                server.wait(15)


def percentile(values, fraction):
    import math

    return sorted(values)[math.ceil(fraction * len(values)) - 1]


def operate(client, method, route_or_file):
    start = time.perf_counter()
    response = (
        client.get(route_or_file)
        if method == "profile"
        else upload(client, route_or_file, "r25-import")
    )
    return {
        "method": method,
        "status": response.status_code,
        "ms": (time.perf_counter() - start) * 1000,
        "response_hash": hashlib.sha256(response.content).hexdigest()
        if method == "profile"
        else None,
    }


def probe(client):
    return client.get("/__r25/status").raise_for_status().json()


def wait_activity(client, minimum):
    for _ in range(180):
        current = probe(client)
        if current["active"] >= minimum:
            return current
        time.sleep(0.01)
    raise RuntimeError("Could not observe expected activity.")


def times(client, count=100):
    ordered = []
    for _ in range(count):
        start = time.perf_counter()
        client.get(EXPLORER).raise_for_status()
        ordered.append((time.perf_counter() - start) * 1000)
    return {"p95_ms": percentile(ordered, 0.95), "samples_ms": ordered}


def run_cell(client, mode, scenario, route, valid, small, corrupt):
    before = client.get("/__r25/status?reset=true").raise_for_status().json()
    start = time.perf_counter()
    jobs = []
    disconnected = False
    with ThreadPoolExecutor(max_workers=3) as drivers:
        futures = []
        if scenario == "disconnect":
            with socket.create_connection(("127.0.0.1", PORT), timeout=3) as peer:
                peer.sendall(
                    (
                        f"GET {small} HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\n"
                        "Connection: close\r\n\r\n"
                    ).encode()
                )
                wait_activity(client, 1)
                disconnected = True
            explorer = times(client)
        else:
            targets = {
                "idle": [],
                "one_profile": [("profile", route)],
                "two_profiles": [("profile", route)] * 2,
                "profile_import": [("profile", route), ("import", valid)],
                "failed": [("profile", corrupt)],
            }[scenario]
            futures = [
                drivers.submit(operate, client, *target)
                for target in targets
                if target[0] == "profile"
            ]
            if scenario in {"one_profile", "two_profiles", "profile_import"}:
                wait_activity(
                    client, 2 if scenario == "two_profiles" and mode != "admission" else 1
                )
            futures.extend(
                drivers.submit(operate, client, *target)
                for target in targets
                if target[0] == "import"
            )
            explorer = times(client)
            jobs = [future.result() for future in futures]
    for _ in range(700):
        after = probe(client)
        if not after["admitted"]:
            break
        time.sleep(0.025)
    else:
        raise RuntimeError("Profile did not release after workload.")
    if after["active"] or after["staged"]:
        raise RuntimeError("Resources remained active after workload.")
    ends = [event for event in after["events"] if "finished" in event]
    expected = 2 if scenario == "two_profiles" else (scenario != "idle")
    assert len(ends) == expected, (mode, scenario, after["events"])
    assert all(job["status"] == (500 if scenario == "failed" else 200) for job in jobs), jobs
    emit(
        event="cell",
        mode=mode,
        scenario=scenario,
        elapsed=time.perf_counter() - start,
        explorer=explorer,
        jobs=jobs,
        disconnected=disconnected,
        server_cpu_s=after["cpu"] - before["cpu"],
        evidence=after,
    )


def environment():
    ps = (
        "$b=Get-CimInstance Win32_Battery;"
        "$c=Get-CimInstance Win32_Processor;"
        "$o=Get-CimInstance Win32_OperatingSystem;"
        "$t=try { @(Get-CimInstance -Namespace root/wmi -Class MSAcpi_ThermalZoneTemperature "
        "-ErrorAction Stop | "
        "Select-Object -ExpandProperty CurrentTemperature) } catch { $null };"
        "[pscustomobject]@{battery=$b.BatteryStatus;charge=$b.EstimatedChargeRemaining;"
        "load=$c.LoadPercentage;mhz=$c.CurrentClockSpeed;free_kib=$o.FreePhysicalMemory;"
        "acpi_temp_tenths_kelvin=$t;power=(powercfg /getactivescheme)} | ConvertTo-Json -Compress"
    )
    return json.loads(
        subprocess.check_output(["pwsh", "-NoProfile", "-Command", ps], text=True, errors="replace")
    )


def client_run(fixture, output, policies):
    output.mkdir(exist_ok=True)
    for mode in policies:
        with TemporaryDirectory(prefix="mlw-r25a-") as temp:
            directory = Path(temp)
            root = directory / "copy"
            shutil.copytree(fixture, root, ignore=shutil.ignore_patterns(".serve.lock"))
            tall = directory / "tall.csv"
            small = directory / "small.csv"
            broken = directory / "broken.csv"
            spec = write_fixture(tall, CAP, "tall")
            mini = write_fixture(small, 10 << 20, "tall")
            invalid = write_fixture(broken, 1 << 20, "wide")
            emit(event="block_start", mode=mode, conditions=environment(), fixture=spec, small=mini)
            with running(root, mode, output / f"{mode}.log") as client:

                def import_case(path, spec):
                    version = upload(client, path, "r25").raise_for_status().json()
                    assert version["digest"] == spec["sha256"]
                    return version, f"/api/v1/dataset-versions/{version['id']}/profile"

                _, route = import_case(tall, spec)
                _, disconnect = import_case(small, mini)
                version, corrupt = import_case(broken, invalid)
                store = BlobStore(Workspace.open(root))
                with store.path(version["digest"]).open("r+b") as handle:
                    handle.write(b"Z")
                expected = client.get(disconnect).raise_for_status().content
                expected_hash = hashlib.sha256(expected).hexdigest()
                for _ in range(5):
                    client.get(EXPLORER).raise_for_status()
                for scenario in (
                    "idle",
                    "one_profile",
                    "two_profiles",
                    "profile_import",
                    "failed",
                    "disconnect",
                ):
                    run_cell(client, mode, scenario, route, tall, disconnect, corrupt)
                solo = []
                for _ in range(3):
                    result = operate(client, "profile", route)
                    assert result["status"] == 200
                    solo.append(result)
                assert len({job["response_hash"] for job in solo}) == 1
                emit(event="tall_median", mode=mode, warm_profile_hash=expected_hash, elapsed=solo)
            emit(event="block_end", mode=mode, conditions=environment())
            time.sleep(5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--policy", choices=POLICIES, nargs="+", default=POLICIES)
    parser.add_argument("--output", type=Path, default=Path(".pytest_cache/r25-logs"))
    parser.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve(args.workspace.resolve(), args.policy[0])
    else:
        client_run(args.workspace.resolve(), args.output, args.policy)


if __name__ == "__main__":
    main()
