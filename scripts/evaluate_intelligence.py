"""Evaluate the frozen metadata corpus independently of the interactive server."""

import ctypes
import json
import math
import statistics
import sys
import tempfile
import time
from pathlib import Path
from threading import Event, Thread

from fastapi.testclient import TestClient
from measure_intelligence import judgments, seed

from ml_workspace.api import create_app
from ml_workspace.database import Database
from ml_workspace.storage import Workspace


def commit():
    # PROCESS_MEMORY_COUNTERS_EX.PrivateUsage, Windows x64.
    values = (ctypes.c_size_t * 10)()
    if not ctypes.windll.kernel32.K32GetProcessMemoryInfo(
        ctypes.c_void_p(-1), ctypes.byref(values), ctypes.sizeof(values)
    ):
        raise ctypes.WinError()
    return values[-1]


def quality(client, partition):
    scores = []
    for text, truth in judgments(partition):
        response = (
            client.post(
                "/api/v1/intelligence/search", json={"q": text, "kind": "experiment", "limit": 10}
            )
            .raise_for_status()
            .json()
        )
        assert response["state"] == "matches"
        ids = [item["id"] for item in response["items"]]
        assert len(set(ids)) == len(ids)
        hits = [int(i in truth) for i in ids]
        gain = sum(h / math.log2(i + 2) for i, h in enumerate(hits))
        ideal = sum(1 / math.log2(i + 2) for i in range(min(10, len(truth))))
        scores.append(
            (
                sum(hits) / len(truth),
                sum(hits[:5]) / 5,
                1 / (hits.index(1) + 1) if any(hits) else 0,
                gain / ideal,
            )
        )
    return dict(zip(["recall", "precision", "mrr", "ndcg"], map(statistics.mean, zip(*scores))))


def evaluate(root, size):
    w = Workspace.initialize(root)
    app = create_app(w.root)
    seed(w, size)
    if size == 52084:
        # 52,084 runs + 46,875 registrations + 40 versions + 1,001 experiments.
        with Database(w).connect() as conn:
            conn.execute("INSERT INTO experiments VALUES (?,?)", (f"{2000:032x}", "stress control"))
    result = {"runs": size}
    index = app.state.intelligence
    with TestClient(app) as client:
        done = Event()
        baseline = commit()
        peak = [baseline]

        def sample():
            while not done.wait(0.01):
                peak[0] = max(peak[0], commit())

        worker = Thread(target=sample, daemon=True)
        worker.start()

        def timed(route):
            start = time.perf_counter()
            response = (
                client.post(
                    "/api/v1/intelligence/" + route,
                    json={
                        "q": "orchard rainfall series1"
                        if route == "search"
                        else "How many runs completed?"
                    },
                )
                .raise_for_status()
                .json()
            )
            assert response["items"], response
            return (time.perf_counter() - start) * 1000

        try:
            cold = {"query": [], "search": []}
            for _ in range(20 if size == 10000 else 1):
                index.close()
                for route in cold:
                    cold[route].append(timed(route))
            result["cold_ms"] = cold
            result["cold_p95"] = {
                k: sorted(v)[math.ceil(len(v) * 0.95) - 1] for k, v in cold.items()
            }
            if size == 10000:
                for name, part in (("development", 0), ("held_out", 1)):
                    result[name] = quality(client, part)
            result["initial_documents"] = index.db.execute("select count(*) from docs").fetchone()[
                0
            ]
            with Database(w).connect() as conn:
                conn.executemany(
                    "insert into experiments values (?,?)",
                    ((f"{1000 + i:032x}", f"new entry {i}") for i in range(100)),
                )
            result["update_ms"] = timed("search")
            db = index.db
            result["documents"] = db.execute("select count(*) from docs").fetchone()[0]
            result["bytes"] = sum(
                db.execute(f"pragma {s}.page_count").fetchone()[0]
                * db.execute(f"pragma {s}.page_size").fetchone()[0]
                for s in ("main", "temp")
            )
        finally:
            done.set()
            worker.join()
        result["peak_delta"] = max(peak[0], commit()) - baseline
        start = time.process_time()
        time.sleep(3)
        result["idle_cpu_pct"] = 100 * (time.process_time() - start) / 3
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        report = evaluate(Path(folder), int(sys.argv[1]))
        Path(sys.argv[2]).write_text(json.dumps(report, indent=2))
        print({k: v for k, v in report.items() if k != "cold_ms"})
