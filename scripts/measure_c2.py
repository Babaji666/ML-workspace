"""Disposable C2 geometry and evidence benchmark using synthetic vectors."""

import argparse
import hashlib
import json
import math
import threading
import time
from dataclasses import asdict
from pathlib import Path

from evaluate_intelligence import commit
from measure_intelligence import seed

from ml_workspace.api import create_app
from ml_workspace.intelligence import cite
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace
from ml_workspace.vector_evidence import EvidenceSource
from ml_workspace.vector_index import BackendIdentity, Scope, VectorIndex
from ml_workspace.vector_relationships import Edge, complete_roles, expand


class Synthetic:
    identity = BackendIdentity(
        "synthetic-sha256",
        "whitespace-v1",
        "fields-v1",
        "two-coordinates",
        "l2",
        "none",
        "fp32",
        "words-128",
    )

    def count(self, text):
        return len(text.split()) + 2

    def embed(self, batch):
        result = []
        for item in batch:
            digest = hashlib.sha256(item.text.encode()).digest()
            a, b = int.from_bytes(digest[:2], "little"), int.from_bytes(digest[2:4], "little")
            theta = int.from_bytes(digest[4:12], "little") / 2**64 * math.tau
            vector = [0.0] * 384
            vector[a % 192] = math.sin(theta)
            vector[192 + b % 192] = math.cos(theta)
            result.append((item.key, vector))
        return result


def timed(fn):
    began = time.perf_counter()
    result = fn()
    return result, time.perf_counter() - began


def peak_commit(action):
    start = commit()
    counts = [start]
    stop = threading.Event()

    def observe():
        while not stop.wait(0.02):
            counts.append(max(counts[-1], commit()))

    monitor = threading.Thread(target=observe)
    monitor.start()
    try:
        result, elapsed = timed(action)
        counts.append(max(counts[-1], commit()))
        return result, elapsed, counts[-1] - start
    finally:
        stop.set()
        monitor.join()


def build(index, records, revision):
    stats, elapsed, memory = peak_commit(lambda: index.build(records, revision, batch_size=16))
    return {"seconds": elapsed, "incremental_private_bytes": memory, **asdict(stats)}


def workspace_benchmark(out, backend=None, query_prefix=""):
    ws = Workspace.initialize((out / "authority").resolve())
    create_app(ws.root)
    seed(ws, 10000)
    service = WorkspaceService(ws)
    benchmark_backend = backend if backend is not None else Synthetic()
    scope = Scope(kind="run", status="COMPLETED")
    scope_fields = asdict(scope)
    with service.database.connect(read_only=True) as db:
        source = EvidenceSource(service, db, ("run",))
        index = VectorIndex(out / "geometry.sqlite", source.workspace, benchmark_backend)
        initial = build(index, source.records(), source.revision)

        def cold_search(text):
            with service.database.connect(read_only=True) as cold_db:
                current = EvidenceSource(service, cold_db, ("run",))
                reader = VectorIndex(out / "geometry.sqlite", current.workspace, benchmark_backend)
                return reader.search(
                    query_prefix + text,
                    current.revision,
                    lambda _: True,
                    scope=scope,
                    revalidate=current.reopen,
                )

        def search(text):
            return index.search(
                query_prefix + text,
                source.revision,
                lambda _: True,
                scope=scope,
                revalidate=source.reopen,
            )

        cold = [timed(lambda: cold_search(f"orchard rainfall sample{n % 7}"))[1] for n in range(20)]
        warm, _, memory = peak_commit(
            lambda: [timed(lambda: search(f"series{n % 5} sample{n % 7}"))[1] for n in range(40)]
        )
        with service.database.connect() as write:
            write.execute(
                "UPDATE runs SET status='RUNNING' WHERE id IN "
                "(SELECT id FROM runs ORDER BY id LIMIT 100)"
            )
        source, reopening = timed(lambda: EvidenceSource(service, db, ("run",)))
        incremental = build(index, source.records(), source.revision)
        incremental["revision_open_seconds"] = reopening
        return {
            "runs": 10000,
            "scope": scope_fields,
            "cold_p95_seconds": sorted(cold)[math.ceil(0.95 * len(cold)) - 1],
            "cold_new_sessions": len(cold),
            "cold_os_cache_flushed": False,
            "warm_p95_seconds": sorted(warm)[math.ceil(0.95 * len(warm)) - 1],
            "search_incremental_private_bytes": memory,
            "initial": initial,
            "incremental_100_changed_runs": incremental,
        }


def stress_benchmark(out):
    index = VectorIndex(out / "stress.sqlite", "stress", Synthetic())

    def records(changed=False):
        for n in range(100000):
            identity = f"{n:07x}"
            detail = f"Synthetic document {identity}"
            if changed and n < 100:
                detail += " revised"
            yield cite("stress", "run", identity, "Document", detail, "run", "#/", detail)

    initial = build(index, records(), lambda: "initial")
    hits, seconds, memory = peak_commit(
        lambda: index.search("Synthetic document 0000030", lambda: "initial", lambda _: True)
    )
    assert len(hits) == 10
    assert initial["computed"] == 100001
    result = {
        "documents": 100000,
        "scan_seconds": seconds,
        "scan_incremental_private_bytes": memory,
        "initial": initial,
    }
    try:
        result["staging"] = build(index, records(True), lambda: "incremental")
    except Exception as exc:
        result["staging_error"] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "remaining_file_bytes": index.file_bytes(),
        }
        # Reopening the previous sealed generation verifies a failed build
        # never replaces it. Its revision would be stale for the new source.
        assert len(index.search("document", lambda: "initial", lambda _: True)) == 10
    return result


def relationship_benchmark():
    results = []
    cases = json.loads(Path("docs/c1/c2-relationship-fixtures.json").read_text())
    for case in cases:
        a, b, c = [
            cite("pilot", "run", ident, title, title, "pilot", "#/", title)
            for ident, title in zip(case["refs"], [case["title"], case["role"], case["wrong"]])
        ]
        # The synthetic authority explicitly records this edge. The
        # deliberately similar negative is only related by membership.
        graph = [Edge(a, c, "membership"), Edge(a, b, case["role"])]
        roles = {"result": {a.citation}, case["role"]: {b.citation}}

        def metrics(ranking):
            return {
                "complete_at": {k: complete_roles(ranking[:k], roles) for k in (3, 5, 10)},
                "ndcg_at_3": sum(
                    1 / math.log2(i + 2) for i, e in enumerate(ranking[:3]) if e in (a, b)
                )
                / (1 + 1 / math.log2(3)),
                "irrelevant_at_3": sum(e == c for e in ranking[:3]),
            }

        base = [a, c]
        expanded = expand(
            base,
            lambda ref: (edge for edge in graph if edge.source == ref),
            lambda _: True,
            lambda edge: edge.kind if edge in graph and edge.kind != "membership" else None,
        )
        results.append(
            {
                "question": case["id"],
                "split": case["split"],
                "base": metrics(base),
                "expanded": metrics([hit.evidence for hit in expanded]),
            }
        )
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    results = (
        stress_benchmark(args.out)
        if args.stress
        else {"workspace": workspace_benchmark(args.out), "relationships": relationship_benchmark()}
    )
    (args.out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
