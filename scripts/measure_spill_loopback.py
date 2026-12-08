"""Exercise a spill-only profile route in a disposable installed-wheel application."""

import argparse
import asyncio
import shutil
import socket
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx
import uvicorn
from fastapi import HTTPException
from measure_attribution import CAP, emit, upload, write_fixture
from measure_profile_transport import Worker
from measure_scheduling import operate, times
from qualify_scheduling import conditions
from starlette.responses import FileResponse, StreamingResponse

from ml_workspace.api import create_app
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace

PORT = 18847
PROFILE = "/api/v1/dataset-versions/{version_id}/profile"


@contextmanager
def server(root, scratch, mode):
    app = create_app(root, local_port=PORT)
    service = WorkspaceService(Workspace.open(root))
    active = set()
    peers = []
    available = []
    completed = []
    supervisor = None

    @asynccontextmanager
    async def lifespan(_app):
        nonlocal supervisor
        try:
            if mode == "spill":
                for _ in range(2):
                    peer = Worker(scratch, "spill")
                    peers.append(peer)
                    available.append(peer)
                emit(event="loopback_ready", seconds=[peer.ready_s for peer in peers])
            elif mode == "packaged":
                from ml_workspace.profile_worker import ProfileSupervisor, ResourceBudget

                supervisor = ProfileSupervisor(
                    scratch,
                    ResourceBudget(5 * 1024**3, 1024**3, 128 * 1024**2, 256 * 1024**2, 10, 120, 15),
                )
            yield
        finally:
            if supervisor is not None:
                await asyncio.to_thread(supervisor.close)
            emit(
                event="loopback_joined",
                mode=mode,
                active=len(active),
                exit=[peer.close(force=bool(active)) for peer in peers],
            )

    app.router.lifespan_context = lifespan

    @app.get("/__bench__/state")
    async def status():
        return {
            "active": len(active),
            "transfers": supervisor.active_transfers if supervisor is not None else len(active),
            "completed": len(completed),
            "jobs": completed[-2:],
        }

    if mode in {"spill", "packaged"}:
        app.router.routes[:] = [
            route for route in app.router.routes if getattr(route, "path", None) != PROFILE
        ]

    if mode == "packaged":
        from ml_workspace.profile_worker import (
            JobIdentity,
            WorkerBusy,
            WorkerDeadlineError,
            WorkerIntegrityError,
            WorkerResourceError,
        )

        @app.get(PROFILE)
        async def packaged(version_id: str):
            if len(active) >= 2:
                raise HTTPException(503, "Profile workers are busy.", headers={"Retry-After": "1"})
            job = uuid4().hex
            active.add(job)

            def produce():
                record = service.dataset_version(version_id)
                return supervisor.profile(
                    service.store.path(record["digest"]), JobIdentity(version_id, record["digest"])
                )

            task = asyncio.create_task(asyncio.to_thread(produce))
            try:
                verified = await asyncio.shield(task)
            except asyncio.CancelledError:

                def cleanup(finished):
                    try:
                        if not finished.cancelled() and finished.exception() is None:
                            finished.result().close()
                    finally:
                        active.discard(job)

                task.add_done_callback(cleanup)
                raise
            except WorkerBusy as error:
                active.remove(job)
                raise HTTPException(503, str(error), headers={"Retry-After": "1"}) from error
            except WorkerResourceError as error:
                active.remove(job)
                raise HTTPException(503, str(error)) from error
            except WorkerDeadlineError as error:
                active.remove(job)
                raise HTTPException(504, str(error)) from error
            except WorkerIntegrityError as error:
                active.remove(job)
                raise HTTPException(500, str(error)) from error
            except Exception:
                active.remove(job)
                raise
            active.remove(job)
            completed.append({"version": version_id, "length": verified.length})

            class VerifiedStream(StreamingResponse):
                async def __call__(self, scope, receive, send):
                    try:
                        await super().__call__(scope, receive, send)
                    finally:
                        verified.close()

            return VerifiedStream(
                verified.chunks(),
                media_type="application/json",
                headers={"Content-Length": str(verified.length)},
            )

    if mode == "spill":

        @app.get(PROFILE)
        async def isolated(version_id: str):
            if not available:
                raise HTTPException(503, "Prototype capacity occupied.")
            peer = available.pop()
            job = uuid4().hex
            linked = scratch / (job + ".csv")
            output = scratch / (job + ".profile")
            active.add(job)

            def release():
                output.unlink(missing_ok=True)
                linked.unlink(missing_ok=True)
                active.remove(job)
                available.append(peer)

            def produce():
                record = service.dataset_version(version_id)
                linked.hardlink_to(service.store.path(record["digest"]))
                return peer.work(linked, job, record["digest"], keep=True) | {"version": version_id}

            task = asyncio.create_task(asyncio.to_thread(produce))
            try:
                result = await asyncio.shield(task)
            except asyncio.CancelledError:
                try:
                    await task
                finally:
                    release()
                raise
            except Exception:
                release()
                raise
            completed.append(result)

            class VerifiedProfile(FileResponse):
                async def __call__(self, scope, receive, send):
                    try:
                        await super().__call__(scope, receive, send)
                    finally:
                        release()

            return VerifiedProfile(output, media_type="application/json")

    process = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="error"))
    thread = threading.Thread(target=process.run, daemon=True)
    thread.start()
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{PORT}", timeout=180, trust_env=False
        ) as client:
            for _ in range(200):
                try:
                    client.get("/api/v1/health").raise_for_status()
                    break
                except httpx.TransportError:
                    time.sleep(0.05)
            else:
                raise RuntimeError("loopback server not ready")
            yield client
    finally:
        process.should_exit = True
        thread.join(20)
        if thread.is_alive():
            raise RuntimeError("loopback server did not drain")


def wait_for(client, number):
    for _ in range(150):
        if client.get("/__bench__/state").json()["active"] == number:
            return
        time.sleep(0.02)
    raise RuntimeError(f"expected {number} admitted jobs")


def cell(client, mode, scenario, targets, expected_hash=None):
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(operate, client, *target) for target in targets]
        if mode != "current" and jobs:
            wait_for(client, sum(method == "profile" for method, _ in targets))
            if mode == "packaged" and scenario == "two_profiles":
                extra = client.get(targets[0][1])
                assert extra.status_code == 503 and extra.headers["Retry-After"] == "1"
                emit(event="loopback_overload", mode=mode, status=503, retry_after="1")
        elif jobs:
            time.sleep(0.05)
        explorer = times(client)
        result = [job.result(timeout=150) for job in jobs]
    assert all(job["status"] == 200 for job in result)
    if expected_hash is not None:
        assert all(
            job["response_hash"] == expected_hash for job in result if job["method"] == "profile"
        )
    if mode != "current":
        wait_for(client, 0)
    emit(
        event="loopback_cell",
        mode=mode,
        scenario=scenario,
        explorer=explorer,
        jobs=result,
        seconds=time.perf_counter() - start,
        state=client.get("/__bench__/state").json(),
    )


def main(seed, browser, smoke, candidate="spill"):
    reference_tall = None
    for mode in ("current", candidate):
        with TemporaryDirectory(prefix="mlw-spill-loopback-") as temporary:
            tmp = Path(temporary)
            root = tmp / "copy"
            scratch = tmp / "scratch"
            scratch.mkdir()
            shutil.copytree(seed, root, ignore=shutil.ignore_patterns(".serve.lock"))
            tall, wide = tmp / "tall.csv", tmp / "wide.csv"
            if not smoke:
                write_fixture(tall, CAP, "tall")
                write_fixture(wide, CAP, "wide")
            dataset = tmp / "browser.csv"
            dataset.write_text(
                ",".join(f"measurement_{i:05}" for i in range(16000))
                + "\n"
                + ",".join(["1"] * 16000)
                + "\n",
                encoding="ascii",
            )
            emit(event="loopback_environment", mode=mode, moment="start", conditions=conditions())
            with server(root, scratch, mode) as client:
                short_id = upload(client, dataset, "spill-browser").raise_for_status().json()["id"]
                short = PROFILE.format(version_id=short_id)
                if not smoke:
                    version = upload(client, tall, "spill-tall").raise_for_status().json()["id"]
                    route = PROFILE.format(version_id=version)
                    profiles = []
                    for _ in range(3):
                        result = operate(client, "profile", route)
                        assert result["status"] == 200
                        profiles.append(result)
                    assert len({item["response_hash"] for item in profiles}) == 1
                    emit(event="loopback_tall", mode=mode, samples=profiles)
                    cell(client, mode, "idle", [])
                    hash_value = profiles[0]["response_hash"]
                    if mode == "current":
                        reference_tall = hash_value
                    else:
                        assert hash_value == reference_tall
                    cell(client, mode, "two_profiles", [("profile", route)] * 2, hash_value)
                    cell(
                        client,
                        mode,
                        "profile_import",
                        [("profile", route), ("import", wide)],
                        hash_value,
                    )
                    if mode != "current":
                        with socket.create_connection(("127.0.0.1", PORT)) as connection:
                            request = f"GET {route} HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\n"
                            connection.sendall((request + "Connection: close\r\n\r\n").encode())
                            wait_for(client, 1)
                        assert client.get("/__bench__/state").json()["active"] == 1
                        wait_for_completion(client)
                        emit(
                            event="loopback_disconnect",
                            mode=mode,
                            admitted_after_disconnect=True,
                            leftovers=len(list(scratch.rglob("*.profile"))),
                        )
                    if mode == "packaged":
                        slow = tmp / "slow.csv"
                        count = 250_000
                        slow.write_text(
                            ",".join(f"measurement_{i:06}" for i in range(count))
                            + "\n"
                            + ",".join(["1"] * count)
                            + "\n",
                            encoding="ascii",
                        )
                        slow_id = (
                            upload(client, slow, "slow-consumer").raise_for_status().json()["id"]
                        )
                        slow_path = PROFILE.format(version_id=slow_id)
                        with socket.socket() as connection:
                            connection.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
                            connection.settimeout(120)
                            connection.connect(("127.0.0.1", PORT))
                            request = f"GET {slow_path} HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\n"
                            connection.sendall((request + "Connection: close\r\n\r\n").encode())
                            first = connection.recv(1024)
                            assert first.startswith(b"HTTP/1.1 200")
                            state = client.get("/__bench__/state").raise_for_status().json()
                            assert state["active"] == 0 and state["transfers"] == 1
                        wait_for_completion(client)
                        assert not list(scratch.rglob("*.profile"))
                        emit(event="loopback_slow_disconnect", mode=mode, leftovers=0)
                export = client.get(short).raise_for_status()
                if mode == "current":
                    reference = (len(export.content), hashlib_sha(export.content))
                else:
                    assert (len(export.content), hashlib_sha(export.content)) == reference
                emit(
                    event="loopback_exact_large",
                    mode=mode,
                    bytes=len(export.content),
                    sha256=hashlib_sha(export.content),
                )
                if browser:
                    subprocess.run(["node", str(browser), str(PORT), short_id, mode], check=True)
            assert not [path for path in scratch.iterdir() if path.name != ".serve.lock"]
            emit(event="loopback_environment", mode=mode, moment="end", conditions=conditions())


def hashlib_sha(data):
    import hashlib

    return hashlib.sha256(data).hexdigest()


def wait_for_completion(client):
    for _ in range(700):
        state = client.get("/__bench__/state").json()
        if state["active"] == state["transfers"] == 0:
            return
        time.sleep(0.1)
    raise RuntimeError("disconnected profile remained active")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("seed", type=Path)
    args.add_argument("--browser", type=Path)
    args.add_argument("--smoke", action="store_true")
    args.add_argument("--candidate", choices=("spill", "packaged"), default="spill")
    options = args.parse_args()
    main(options.seed.resolve(), options.browser, options.smoke, options.candidate)
