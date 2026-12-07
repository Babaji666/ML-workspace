"""Measure a disposable copy of a workspace with a qualified Wine tree.

Run with the selected checkout or installed wheel's Python and its test extras.
Use --trace for SQL and allocation measurements in a separate process.
"""

import argparse
import io
import json
import math
import shutil
import statistics
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from ml_workspace import inference_model, playground_models
from ml_workspace.api import create_app
from ml_workspace.database import Database
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace


def measure(operation, count):
    start = time.perf_counter_ns()
    first = operation()
    cold = (time.perf_counter_ns() - start) / 1e6
    first.raise_for_status()
    for _ in range(5):
        operation().raise_for_status()
    cpu = time.process_time()
    samples = []
    for _ in range(count):
        start = time.perf_counter_ns()
        result = operation()
        samples.append((time.perf_counter_ns() - start) / 1e6)
        result.raise_for_status()
    return {
        "cold_ms": cold,
        "median_ms": statistics.median(samples),
        "p95_ms": sorted(samples)[math.ceil(count * 0.95) - 1],
        "cpu_seconds": time.process_time() - cpu,
        "response_bytes": len(result.content),
        "samples_ms": samples,
    }


@contextmanager
def trace_database(statements):
    original = Database.connect

    @contextmanager
    def traced(instance, **kwargs):
        with original(instance, **kwargs) as conn:
            conn.set_trace_callback(statements.append)
            yield conn

    Database.connect = traced
    try:
        yield
    finally:
        Database.connect = original


def collections(client, service, run, count):
    for total in (200, 1_000, 10_000):
        with service.database.connect() as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO experiments VALUES (?, ?)",
                [(f"scale-exp-{i}", f"Scale experiment {i}") for i in range(total)],
            )
            conn.executemany(
                """INSERT OR IGNORE INTO runs
                (id, experiment_id, dataset_version_id, status, started_at, ended_at)
                VALUES (?, ?, ?, 'COMPLETED', ?, ?)""",
                (
                    (
                        f"scale-{i:05d}",
                        f"scale-exp-{i}",
                        run["dataset_version_id"],
                        run["started_at"],
                        run["ended_at"],
                    )
                    for i in range(total)
                ),
            )
            conn.executemany(
                "INSERT OR IGNORE INTO metrics VALUES (?, ?, ?)",
                ((f"scale-{i:05d}", f"metric-{i % 1_000}", i / total) for i in range(total)),
            )
        for endpoint in (
            "/runs?limit=50",
            f"/runs?limit=50&offset={total - 50}",
            "/runs?limit=50&q=scale",
            "/experiments?limit=50",
            "/metric-keys?limit=50",
            "/dataset-versions?limit=50",
            "/overview",
        ):
            print(
                json.dumps(
                    {
                        "synthetic_runs": total,
                        "endpoint": endpoint,
                        **measure(lambda: client.get("/api/v1" + endpoint), count),
                    }
                )
            )


def datasets(client, count):
    for target in (1 << 20, 10 << 20, 100 << 20):
        row = b"1.0,recorded value,2.5\n"
        prefix = b"x,description,y\n"
        data = prefix + row * ((target - len(prefix)) // len(row))
        start = time.perf_counter()
        response = client.post(
            "/api/v1/dataset-versions",
            data={"name": "scale-csv", "operation_id": str(uuid4())},
            files={"file": ("data.csv", io.BytesIO(data), "text/csv")},
        )
        response.raise_for_status()
        print(
            json.dumps(
                {"dataset_bytes": len(data), "import_ms": (time.perf_counter() - start) * 1_000}
            )
        )
        path = "/api/v1/dataset-versions/" + response.json()["id"]
        for query in ("/profile", "/histogram?column=x&bins=10"):
            print(
                json.dumps(
                    {
                        "dataset_bytes": len(data),
                        "endpoint": query,
                        **measure(lambda: client.get(path + query), count),
                    }
                )
            )

        if target == 100 << 20:
            ordinary = measure(lambda: client.get("/api/v1/runs?limit=25"), 40)
            print(
                json.dumps(
                    {
                        "ordinary_explorer": ordinary,
                        **mixed_profile_reads(client, path + "/profile"),
                    }
                )
            )


def mixed_profile_reads(client, profile_path):
    barrier = Barrier(3)

    def profile():
        barrier.wait(timeout=10)
        result = measure_single(lambda: client.get(profile_path))
        return result

    with ThreadPoolExecutor(max_workers=2) as workers:
        jobs = [workers.submit(profile) for _ in range(2)]
        barrier.wait(timeout=10)
        result = measure(lambda: client.get("/api/v1/runs?limit=25"), 40)
    return {"mixed_explorer": result, "profile_ms": [job.result() for job in jobs]}


def measure_single(operation):
    start = time.perf_counter_ns()
    operation().raise_for_status()
    return (time.perf_counter_ns() - start) / 1e6


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("--samples", type=int, default=100)
    cli.add_argument("--trace", action="store_true")
    cli.add_argument(
        "--workload", choices=("artifacts", "collections", "datasets"), default="artifacts"
    )
    args = cli.parse_args()
    if args.samples < 1:
        cli.error("--samples must be positive")
    with TemporaryDirectory(prefix="mlw-scalability-") as temporary:
        workspace = Path(temporary) / "copy"
        shutil.copytree(args.workspace, workspace, ignore=shutil.ignore_patterns(".serve.lock"))
        service = WorkspaceService(Workspace.open(workspace))
        with TestClient(create_app(workspace), base_url="http://localhost") as client:
            runs = client.get("/api/v1/runs").json()["items"]
            tree = next(run for run in runs if run["parameters"].get("model") == "tree")
            run = service.run(tree["id"])
            if args.workload == "collections":
                collections(client, service, run, args.samples)
                return
            if args.workload == "datasets":
                datasets(client, args.samples)
                return
            path = f"/api/v1/runs/{run['id']}/playground"
            model = next(a for a in run["artifacts"] if a["name"] == "model.pkl")
            for total in (0, 100, 1_000, 10_000):
                with service.database.connect() as conn:
                    conn.execute("DELETE FROM artifacts WHERE name GLOB 'benchmark-*.txt'")
                    conn.executemany(
                        "INSERT INTO artifacts VALUES (?, ?, ?)",
                        (
                            (run["id"], f"benchmark-{i:05d}.txt", model["digest"])
                            for i in range(total)
                        ),
                    )
                if args.trace:
                    statements = []
                    reads = []
                    original_read = inference_model._verified_bytes

                    def counted_read(service, entry, limit):
                        start = time.perf_counter_ns()
                        data = original_read(service, entry, limit)
                        reads.append(
                            {
                                "name": entry.get("name", "snapshot"),
                                "bytes": len(data),
                                "verified_read_ms": (time.perf_counter_ns() - start) / 1e6,
                            }
                        )
                        return data

                    tracemalloc.start()
                    with (
                        trace_database(statements),
                        patch.object(inference_model, "_verified_bytes", counted_read),
                        patch.object(playground_models, "_verified_bytes", counted_read),
                    ):
                        response = client.get(path)
                    assert response.json()["state"] == "available"
                    peak = tracemalloc.get_traced_memory()[1]
                    tracemalloc.stop()
                    plans = []
                    with service.database.connect() as conn:
                        for sql in statements:
                            if sql.lstrip().upper().startswith("SELECT"):
                                plans.append(
                                    {
                                        "plan": [
                                            row[3]
                                            for row in conn.execute("EXPLAIN QUERY PLAN " + sql)
                                        ],
                                        "rows": len(conn.execute(sql).fetchall()),
                                    }
                                )
                    print(
                        json.dumps(
                            {
                                "artifact_count": total,
                                "peak_bytes": peak,
                                "selects": plans,
                                "reads": reads,
                            }
                        )
                    )
                else:
                    print(
                        json.dumps(
                            {
                                "artifact_count": total,
                                **measure(lambda: client.get(path), args.samples),
                            }
                        )
                    )


if __name__ == "__main__":
    main()
