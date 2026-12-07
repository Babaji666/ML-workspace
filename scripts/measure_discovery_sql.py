"""Attribute discovery SQL and lock waits on disposable baseline copies."""

import argparse
import json
import shutil
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from measure_attribution import connection
from measure_scalability import measure, trace_database

from ml_workspace.service import WorkspaceService
from ml_workspace.storage import BlobStore, Workspace


def seed(service, count, template, distribution):
    with service.database.connect() as database:
        database.execute("INSERT INTO experiments VALUES ('r1-exp','R1 dedicated experiment')")
        if distribution == "many":
            database.executemany(
                "INSERT INTO experiments VALUES (?, ?)",
                [(f"r1-exp-{i:06d}", f"R1 experiment {i:06d}") for i in range(count)],
            )
        database.executemany(
            """INSERT INTO runs
            (id, experiment_id, dataset_version_id, status, started_at, ended_at)
            VALUES (?, ?, ?, 'COMPLETED', ?, ?)""",
            (
                (
                    f"r1-run-{i:06d}",
                    f"r1-exp-{i:06d}" if distribution == "many" else "r1-exp",
                    template["dataset_version_id"],
                    template["started_at"],
                    template["ended_at"],
                )
                for i in range(count)
            ),
        )
        database.executemany(
            "INSERT INTO datasets VALUES (?, ?)",
            ((f"r1-data-{i:06d}", f"R1 dataset {i:06d}") for i in range(count)),
        )
        digest = template["dataset_version"]["digest"]
        database.executemany(
            "INSERT INTO dataset_versions VALUES (?, ?, ?, 'r1.csv', ?, ?)",
            (
                (
                    f"r1-version-{i:06d}",
                    f"r1-data-{i:06d}",
                    digest,
                    template["started_at"],
                    f"r1-source-{i:06d}",
                )
                for i in range(count)
            ),
        )


def sql_report(service, client, path):
    statements = []
    path_calls = []
    original_path = BlobStore.path

    def counted_path(store, digest):
        path_calls.append(digest)
        return original_path(store, digest)

    with trace_database(statements), patch.object(BlobStore, "path", counted_path):
        client.get(path).raise_for_status()
    assert not path_calls
    with service.database.connect(read_only=True) as conn:
        report = []
        conn.execute("BEGIN")
        for sql in (s for s in statements if s.lstrip().upper().startswith("SELECT")):
            plan = [row[3] for row in conn.execute("EXPLAIN QUERY PLAN " + sql)]
            times = []
            for _ in range(6):
                start = time.perf_counter_ns()
                rows = conn.execute(sql).fetchall()
                times.append((time.perf_counter_ns() - start) / 1e6)
            batches = 0

            def count_vm_work():
                nonlocal batches
                batches += 1
                return 0

            conn.set_progress_handler(count_vm_work, 100)
            try:
                conn.execute(sql).fetchall()
            finally:
                conn.set_progress_handler(None, 0)
            report.append(
                {
                    "plan": plan,
                    "rows_returned": len(rows),
                    "ms": times,
                    "vm_instructions_lower_bound": 100 * batches,
                    "sql": sql,
                }
            )
    return report


def lock_probe(service, client, path):
    locked = threading.Event()
    release = threading.Event()
    completed = threading.Event()
    hold = {}

    def hold_database():
        with service.database.connect() as conn:
            conn.execute("BEGIN EXCLUSIVE")
            start = time.perf_counter()
            locked.set()
            assert release.wait(3)
        hold["held_ms"] = (time.perf_counter() - start) * 1000

    def read():
        start = time.perf_counter()
        response = client.get(path)
        hold.update(status=response.status_code, response_ms=(time.perf_counter() - start) * 1000)
        completed.set()

    writer = threading.Thread(target=hold_database)
    writer.start()
    assert locked.wait(3)
    reader = threading.Thread(target=read)
    reader.start()
    time.sleep(0.2)
    hold["read_completed_before_release"] = completed.is_set()
    release.set()
    writer.join(3)
    reader.join(3)
    assert not reader.is_alive() and not writer.is_alive()
    assert hold["status"] == 200
    return hold


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("--port", type=int, default=18820)
    cli.add_argument("--samples", type=int, default=100)
    cli.add_argument("--distribution", choices=("single", "many"), default="single")
    args = cli.parse_args()
    for total in (200, 1_000, 10_000):
        with TemporaryDirectory(prefix="mlw-r1-sql-") as temporary:
            root = Path(temporary) / "copy"
            shutil.copytree(args.workspace, root, ignore=shutil.ignore_patterns(".serve.lock"))
            service = WorkspaceService(Workspace.open(root))
            with connection(root, args.port, "inproc", False) as client:
                sample = client.get("/api/v1/runs?limit=1").json()["items"][0]
                seed(service, total, service.run(sample["id"]), args.distribution)
                paths = (
                    "/runs?limit=50",
                    f"/runs?limit=50&offset={total - 50}",
                    "/runs?limit=50&experiment_id=r1-exp&q=R1"
                    if args.distribution == "single"
                    else "/runs?limit=50&q=R1",
                    "/experiments?limit=50",
                    f"/dataset-versions?limit=50&offset={total - 50}",
                    "/overview",
                )
                for path in paths:
                    endpoint = "/api/v1" + path
                    data = measure(lambda: client.get(endpoint), args.samples)
                    print(
                        json.dumps(
                            {
                                "count": total,
                                "path": path,
                                "mode": "headline",
                                "distribution": args.distribution,
                                **data,
                            }
                        ),
                        flush=True,
                    )
                    report = sql_report(service, client, endpoint)
                    if path.startswith("/runs"):
                        assert len(report) == 4
                    print(
                        json.dumps(
                            {
                                "count": total,
                                "path": path,
                                "mode": "SQL replay",
                                "distribution": args.distribution,
                                "statements": report,
                            }
                        ),
                        flush=True,
                    )
                report = lock_probe(service, client, "/api/v1/runs?limit=50")
                print(
                    json.dumps(
                        {
                            "count": total,
                            "mode": "controlled SQLite lock",
                            "distribution": args.distribution,
                            **report,
                        }
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    main()
