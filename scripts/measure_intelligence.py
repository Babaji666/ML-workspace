"""Disposable matched controls and frozen retrieval judgments. Run with dev Python."""

import argparse
import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from measure_scalability import measure

from ml_workspace.api import create_app
from ml_workspace.database import Database
from ml_workspace.storage import Workspace

TOPICS = [
    "orchard rainfall",
    "urban traffic",
    "battery cycling",
    "coastal tides",
    "steel fatigue",
    "pump vibration",
    "solar forecast",
    "wheat yield",
    "motor torque",
    "river sediment",
    "freight demand",
    "grid stability",
    "sensor drift",
    "cloud cover",
    "ocean salinity",
    "forest density",
    "retail sales",
    "bridge strain",
    "wind speed",
    "water pressure",
    "engine noise",
    "valley frost",
    "canopy height",
    "air pollution",
    "grain moisture",
    "rail delays",
    "building heat",
    "crop rotation",
    "machine wear",
    "soil erosion",
    "power demand",
    "lake depth",
    "flood risk",
    "turbine speed",
    "market volume",
    "snow cover",
    "supply chain",
    "traffic flow",
    "carbon uptake",
    "surface frost",
]


def judgments(split):
    for i, topic in enumerate(TOPICS):
        if i % 2 != split:
            continue
        for group in range(5):
            for q in [f"{topic} series{group}", f"series{group} {topic.upper()}"]:
                yield q, {f"{i * 25 + group * 5 + j:032x}" for j in range(5)}


def seed(w, n):
    with Database(w).connect() as c:
        c.execute("insert into blobs values (?,1)", ("a" * 64,))
        for i, topic in enumerate(TOPICS):
            c.execute("insert into datasets values (?,?)", (f"{i + 1:032x}", topic))
            c.execute(
                "insert into dataset_versions values (?,?,?,?,?,?)",
                (f"{i + 1:032x}", f"{i + 1:032x}", "a" * 64, "test.csv", "2026-01-01", str(i)),
            )
        c.executemany(
            "insert into experiments values (?,?)",
            (
                (f"{i:032x}", f"{TOPICS[i // 25]} series{i % 25 // 5} sample{i % 5}")
                for i in range(1000)
            ),
        )
        c.executemany(
            "insert into runs(id,experiment_id,dataset_version_id,status,started_at) "
            "values (?,?,?,?,?)",
            (
                (
                    f"{i:032x}",
                    f"{i % 1000:032x}",
                    f"{i % 1000 // 25 + 1:032x}",
                    "FAILED" if i % 10 == 0 else "COMPLETED",
                    "2026-01-01",
                )
                for i in range(n)
            ),
        )
        c.executemany(
            "insert into artifacts values (?,?,?)",
            ((f"{i:032x}", "model.pkl", "a" * 64) for i in range(n) if i % 10),
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--candidate", action="store_true")
    p.add_argument("--size", type=int, default=10000)
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as t:
        w = Workspace.initialize(Path(t))
        app = create_app(w.root)
        seed(w, args.size)
        with TestClient(app) as client:
            data = {
                path: measure(lambda: client.get("/api/v1/" + path), 40)
                for path in ("overview", "runs", "models", "experiments?q=rainfall")
            }
            if args.candidate:
                for route, q in (
                    ("query", "How many runs completed?"),
                    ("search", "orchard rainfall series1"),
                ):
                    data[route] = measure(
                        lambda: client.post("/api/v1/intelligence/" + route, json={"q": q}), 40
                    )
            args.out.write_text(json.dumps(data))
            print({k: (round(v["cold_ms"], 2), round(v["p95_ms"], 2)) for k, v in data.items()})


if __name__ == "__main__":
    main()
