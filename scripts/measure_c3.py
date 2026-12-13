"""Matched C3 latency, citation replay and context measurements on disposable data."""

import argparse
import json
import math
import re
import time
from importlib.resources import files
from pathlib import Path

from measure_c2 import peak_commit
from measure_intelligence import seed

from ml_workspace.api import create_app
from ml_workspace.context_packet import pack_context
from ml_workspace.evidence_search import Index
from ml_workspace.retrieval import Request, retrieve
from ml_workspace.retrieval_sources import workspace_retrieval
from ml_workspace.retrieval_trace import TraceMismatch, capture, export, replay
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace


def tokens(text):
    """Deterministic synthetic tokenizer including punctuation and JSON."""
    return len(re.findall(r"\w+|[^\w\s]", text))


def p95(values):
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


class TimedIndex(Index):
    def lookup(self, *args, **kwargs):
        start = time.perf_counter()
        try:
            return super().lookup(*args, **kwargs)
        finally:
            self.elapsed = time.perf_counter() - start


def run(folder):
    folder.mkdir(parents=True, exist_ok=False)
    workspace = Workspace.initialize((folder / "workspace").resolve())
    create_app(workspace.root)
    seed(workspace, 10000)
    service = WorkspaceService(workspace)
    index = TimedIndex(service, lambda: False)

    def measure(authority):
        backend, overhead, full, packing = [], [], [], []
        for iteration in range(45):
            request = Request(discovery=f"series{iteration % 5}", kind="experiment")
            start = time.perf_counter()
            packet = retrieve(request, authority)
            elapsed = time.perf_counter() - start
            assert packet.decision == "supported" and len(packet.support) == 20
            start = time.perf_counter()
            packed = pack_context(
                packet,
                tokens,
                allowance=2048,
                reserved=256,
                instructions="Use evidence and cite the source.",
            )
            pack_time = time.perf_counter() - start
            assert packed.tokens + packed.reserved <= 2048
            if iteration >= 5:
                full.append(elapsed * 1000)
                backend.append(index.elapsed * 1000)
                overhead.append((elapsed - index.elapsed) * 1000)
                packing.append(pack_time * 1000)
        return {
            "full_warm_p95_ms": p95(full),
            "lexical_warm_p95_ms": p95(backend),
            "orchestration_p95_ms": p95(overhead),
            "packing_p95_ms": p95(packing),
            "samples": len(overhead),
            "warmups": 5,
            "tokens": packed.tokens,
            "reserve": packed.reserved,
            "included": len(packed.citations),
            "omitted": len(packed.skipped),
        }

    try:
        with workspace_retrieval(service, index) as source:
            metrics, seconds, memory = peak_commit(lambda: measure(source))
            result = {**metrics, "incremental_private_bytes": memory, "elapsed_s": seconds}
        manifest = files("ml_workspace").joinpath("build-manifest.json")
        build = (
            json.loads(manifest.read_text(encoding="utf-8"))["commit"]
            if manifest.is_file()
            else "local-source"
        )
        trace_args = {"build": build, "configuration": "lexical-scoped-v1"}
        request = Request(fact="how many datasets", discovery="orchard rainfall", kind="all")
        with workspace_retrieval(service, index, durable_trace=True) as source:
            packet = retrieve(request, source)
            assert packet.claims[0].decision == "supported"
            packed = pack_context(
                packet,
                tokens,
                allowance=2048,
                reserved=256,
                instructions="Use evidence and cite the source.",
            )
            tight = pack_context(
                packet,
                tokens,
                allowance=100,
                reserved=24,
                instructions="Use evidence and cite the source.",
            )
            assert tight.reason == "context-budget" and tight.packet_decision == packet.decision
            assert not tight.citations and tight.tokens + tight.reserved <= 100
            result["tight_budget"] = {
                "allowance": 100,
                "reserved": 24,
                "decision": tight.decision,
                "reason": tight.reason,
                "packet_decision": packet.decision,
            }
            trace = capture(
                request,
                packet,
                enabled=True,
                packing={
                    "tokens": packed.tokens,
                    "reserved": packed.reserved,
                    "included": len(packed.citations),
                    "mandatory": len(packed.mandatory),
                },
                **trace_args,
            )
            assert capture(request, packet, **trace_args) is None
            export(folder / "trace.json", trace)
        with workspace_retrieval(service, index, durable_trace=True) as reopened:
            assert replay(trace, request, reopened, **trace_args).identity == packet.identity
            result["trace_reopened_session"] = True
        with service.database.connect() as db:
            db.execute("UPDATE datasets SET name='changed' WHERE id=(SELECT min(id) FROM datasets)")
        with workspace_retrieval(service, index, durable_trace=True) as changed:
            try:
                replay(trace, request, changed, **trace_args)
            except TraceMismatch:
                result["trace_revision_refused"] = True
            else:
                raise AssertionError("Stale trace replay was accepted.")
        result["trace_bytes"] = len(trace.encode())
        result["trace_build"] = build
        result["orchestration_gate_ms"] = 50
        result["orchestration_gate_passed"] = result["orchestration_p95_ms"] <= 50
        return result
    finally:
        index.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = run(args.output)
    (args.output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    if not result["orchestration_gate_passed"]:
        raise SystemExit(1)
