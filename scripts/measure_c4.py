"""Measure fresh C4 cases on a disposable workspace without a model."""

import argparse
import gzip
import json
import runpy
import time
from pathlib import Path

from fastapi.testclient import TestClient
from measure_c2 import peak_commit
from measure_c3 import p95
from measure_intelligence import seed

import ml_workspace
from ml_workspace.api import create_app
from ml_workspace.retrieval import Request, retrieve
from ml_workspace.retrieval_sources import workspace_retrieval
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace


def measure(folder, baseline=False):
    folder.mkdir(parents=True, exist_ok=False)
    fixture = runpy.run_path("tests/test_c3_science.py")
    sample = fixture["sample"]
    workspace = Workspace.initialize((folder / "workspace").resolve())
    app = create_app(workspace.root)
    seed(workspace, 10000)
    service = WorkspaceService(workspace)
    a = sample(service, 91000, method="chronological")
    b = sample(service, 91001, method="randomized", validation=(2, 3))
    c = sample(service, 91002, permutation=True)
    cases = [
        ("can these validation scores be pooled", [a, b]),
        ("are these validation protocols equivalent", [a, b]),
        ("can permutation importance establish the outcome of retraining", [c]),
    ]
    packet_url = "/api/v1/intelligence/packet"
    index = app.state.intelligence
    # Use the app-owned service and authority identity for both paths.
    authority_service = index.service
    lookups = []
    lookup = index.lookup

    def timed_lookup(*args, **kwargs):
        start = time.perf_counter()
        try:
            return lookup(*args, **kwargs)
        finally:
            lookups.append((time.perf_counter() - start) * 1000)

    index.lookup = timed_lookup
    with TestClient(app) as client:
        def science():
            direct, http, inspections = [], [], []
            actual = {}
            for n in range(45):
                fact, runs = cases[n % len(cases)]
                request = Request(fact=fact, runs=runs)
                start = time.perf_counter()
                with workspace_retrieval(authority_service, index) as source:
                    result = retrieve(request, source)
                direct_time = (time.perf_counter() - start) * 1000
                assert result.claims[0].category == "negative-explanation"
                if not baseline:
                    start = time.perf_counter()
                    response = client.post(packet_url, json={
                        "version": 1, "request": {"fact": fact, "runs": runs},
                    }).raise_for_status()
                    total = (time.perf_counter() - start) * 1000
                    packet = response.json()["packet"]
                    citation = packet["authority"][0]["citation"]
                    start = time.perf_counter()
                    opened = client.get(
                        "/api/v1/intelligence/evidence/" + citation
                    ).raise_for_status()
                    inspect = (time.perf_counter() - start) * 1000
                    assert opened.json()["citation"] == citation
                    assert packet["claims"][0]["value"] == result.claims[0].value
                    actual[fact] = {
                        "claims": packet["claims"],
                        "citation_status": opened.status_code,
                    }
                if n >= 5:
                    direct.append(direct_time)
                    if not baseline:
                        http.append(total)
                        inspections.append(inspect)
            return {"samples": len(direct), "internal_p95_ms": p95(direct),
                    "packet_http_p95_ms": p95(http) if http else None,
                    "inspection_http_p95_ms": p95(inspections) if inspections else None,
                    "examples": actual}

        scientific, _, scientific_memory = peak_commit(science)
        scientific["incremental_sampled_private_bytes"] = scientific_memory
        workflow = {}
        if not baseline:
            def search():
                full, overhead = [], []
                for n in range(45):
                    lookups.clear()
                    start = time.perf_counter()
                    response = client.post(packet_url, json={
                        "version": 1, "request": {"discovery": f"series{n % 5}", "limit": 10},
                    }).raise_for_status()
                    total = (time.perf_counter() - start) * 1000
                    assert response.json()["packet"]["routes"][0]["state"] == "matches"
                    if n >= 5:
                        full.append(total)
                        overhead.append(total - sum(lookups))
                return {"samples": len(full), "http_p95_ms": p95(full),
                        "http_minus_index_p95_ms": p95(overhead),
                        "overhead_gate_ms": 50, "passes": p95(overhead) <= 50}
            workflow, _, workflow_memory = peak_commit(search)
            workflow["incremental_sampled_private_bytes"] = workflow_memory

    static = Path(ml_workspace.__file__).parent / "static/assets"
    entry = next(static.glob("index-*.js"))
    return {
        "scientific": scientific,
        "workflow": workflow,
        "startup_js": entry.name,
        "startup_gzip_bytes": len(gzip.compress(entry.read_bytes(), mtime=0)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    report = measure(args.directory, args.baseline)
    (args.directory / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({**report, "scientific": {
        k: v for k, v in report["scientific"].items() if k != "examples"
    }}, indent=2))
