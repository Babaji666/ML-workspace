"""Check saturation with a disconnected caller and middle-offset discovery on disposable copies."""

import argparse
import hashlib
import shutil
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import connection, emit, upload, write_fixture
from measure_discovery_sql import seed
from measure_scalability import measure
from measure_scheduling import EXPLORER, POLICIES, PORT, environment, operate, probe, running

from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace


def middle_pages(fixture, build):
    emit(event="environment", build=build, moment="start", conditions=environment())
    for count in (200, 1000, 10000):
        with TemporaryDirectory(prefix="mlw-r25-mid-") as temporary:
            root = Path(temporary) / "copy"
            shutil.copytree(fixture, root, ignore=shutil.ignore_patterns(".serve.lock"))
            service = WorkspaceService(Workspace.open(root))
            with connection(root, PORT, "loopback", False) as client:
                item = client.get(EXPLORER).raise_for_status().json()["items"][0]
                seed(service, count, service.run(item["id"]), "many")
                for sort in ("newest", "oldest"):
                    path = f"/api/v1/runs?limit=50&offset={count // 2}&sort={sort}"
                    response = client.get(path).raise_for_status()
                    emit(
                        event="middle",
                        build=build,
                        count=count,
                        sort=sort,
                        total=response.json()["total"],
                        sha256=hashlib.sha256(response.content).hexdigest(),
                        **measure(lambda: client.get(path), 100),
                    )
    emit(event="environment", build=build, moment="end", conditions=environment())


def wait_admitted(client, number):
    for _ in range(150):
        if probe(client)["admitted"] == number:
            return
        time.sleep(0.015)
    raise RuntimeError(f"Could not observe {number} simultaneous admissions.")


def capacity(fixture, logs, modes):
    for mode in modes:
        with TemporaryDirectory(prefix="mlw-r25-limit-") as temporary:
            workspace = Path(temporary) / "copy"
            shutil.copytree(fixture, workspace, ignore=shutil.ignore_patterns(".serve.lock"))
            source = Path(temporary) / "fixture.csv"
            spec = write_fixture(source, 30 << 20, "tall")
            with running(workspace, mode, logs / f"{mode}-limit.log") as client:
                version = upload(client, source, "r25-limit").raise_for_status().json()
                assert version["digest"] == spec["sha256"]
                path = f"/api/v1/dataset-versions/{version['id']}/profile"
                expected = operate(client, "profile", path)
                assert expected["status"] == 200
                client.get("/__r25/status?reset=true").raise_for_status()
                with ThreadPoolExecutor(max_workers=1) as driver:
                    with socket.create_connection(("127.0.0.1", PORT), timeout=3) as disconnected:
                        request = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\n"
                        disconnected.sendall((request + "Connection: close\r\n\r\n").encode())
                        wait_admitted(client, 1)
                        connected = driver.submit(operate, client, "profile", path)
                        wait_admitted(client, 2)
                    excess = operate(client, "profile", path)
                    second = connected.result()
                assert excess["status"] == (200 if mode == "current" else 503), excess
                assert second["response_hash"] == expected["response_hash"]
                wait_admitted(client, 0)
                recovered = operate(client, "profile", path)
                observed = probe(client)
                assert recovered["response_hash"] == expected["response_hash"]
                assert observed["active"] == observed["staged"] == 0
                emit(
                    event="capacity",
                    mode=mode,
                    second=second,
                    excess=excess,
                    recovered=recovered,
                    worker_records=observed["events"],
                    active_after=observed["active"],
                    staged_after=observed["staged"],
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("check", choices=("capacity", "middle"))
    parser.add_argument("--build", default="candidate")
    parser.add_argument("--policy", nargs="+", choices=POLICIES, default=POLICIES)
    parser.add_argument("--logs", type=Path, default=Path(".pytest_cache/r25-logs"))
    args = parser.parse_args()
    if args.check == "middle":
        middle_pages(args.workspace.resolve(), args.build)
    else:
        args.logs.mkdir(exist_ok=True)
        capacity(args.workspace.resolve(), args.logs, args.policy)
