"""Disposable benchmark for exact profile framing and file handoff on Windows."""

import argparse
import ctypes
import hashlib
import json
import multiprocessing as mp
import threading
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import CAP, emit, write_fixture
from measure_retention import Memory, windows_memory
from qualify_scheduling import conditions

from ml_workspace import profile

FRAME = 64 * 1024
CONTROL = 4096
ENCODER = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def digest_file(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def send(conn, value):
    data = json.dumps(value, ensure_ascii=True).encode()
    if len(data) > CONTROL:
        raise ValueError("control exceeds frame budget")
    conn.send_bytes(data)


def receive(conn):
    return json.loads(conn.recv_bytes(CONTROL))


def chunks(result):
    pending = bytearray()
    for token in ENCODER.iterencode(result):
        encoded = token.encode()
        for start in range(0, len(encoded), FRAME):
            part = encoded[start : start + FRAME]
            if len(part) + len(pending) > FRAME:
                yield bytes(pending)
                pending.clear()
            pending.extend(part)
    if pending:
        yield bytes(pending)


def worker(conn, root, mode, trace):
    send(conn, {"ready": True})
    if trace:
        tracemalloc.start()
    while request := receive(conn):
        job = request["job"]
        fixture = root / request["input"]
        if trace:
            tracemalloc.reset_peak()
        start = time.perf_counter()
        if digest_file(fixture) != request["digest"]:
            send(conn, {"rejected": "input digest"})
            continue
        verified = time.perf_counter()
        result = profile.profile_csv(fixture)
        parsed = time.perf_counter()
        stats_memory = windows_memory()
        stats_trace = tracemalloc.get_traced_memory() if trace else None
        identity = {"job": job, "input": request["digest"]}
        if mode == "pipe":
            send(conn, identity)
        sink = (root / (job + ".profile")).open("xb") if mode == "spill" else None
        digest = hashlib.sha256()
        size = 0
        try:
            for frame in chunks(result):
                size += len(frame)
                if size > request["bound"]:
                    raise ValueError("aggregate profile byte budget")
                digest.update(frame)
                if sink is None:
                    conn.send_bytes(frame)
                else:
                    sink.write(frame)
        finally:
            if sink is not None:
                sink.close()
        if mode == "pipe":
            conn.send_bytes(b"")
        del result
        send(
            conn,
            identity
            | {
                "size": size,
                "sha256": digest.hexdigest(),
                "verify_s": verified - start,
                "profile_s": parsed - verified,
                "encode_and_send_s": time.perf_counter() - parsed,
                "statistics_memory": stats_memory,
                "statistics_traced": stats_trace,
                "released_memory": windows_memory(),
                "transport_traced": tracemalloc.get_traced_memory() if trace else None,
            },
        )


def validate(reply, job, input_digest, digest, size, bound):
    if (
        reply["job"] != job
        or reply["input"] != input_digest
        or reply["sha256"] != digest
        or reply["size"] != size
        or not 0 < size <= bound
    ):
        raise ValueError("profile completion binding failed")


class Worker:
    def __init__(self, root, mode, trace=False):
        self.mode = mode
        self.root = root
        context = mp.get_context("spawn")
        self.conn, child = context.Pipe()
        self.process = context.Process(target=worker, args=(child, root, mode, trace))
        start = time.perf_counter()
        self.process.start()
        child.close()
        try:
            if not self.conn.poll(10) or receive(self.conn) != {"ready": True}:
                raise RuntimeError("worker readiness")
        except BaseException:
            self.close(force=True)
            raise
        self.ready_s = time.perf_counter() - start

    def work(self, path, job, snapshot_digest, *, keep=False):
        bound = 4096 + 320 * path.stat().st_size
        start = time.perf_counter()
        digest = hashlib.sha256()
        size = 0
        output = self.root / (job + ".profile")
        complete = False
        send(self.conn, {"job": job, "input": path.name, "digest": snapshot_digest, "bound": bound})
        try:
            if self.mode == "pipe":
                if receive(self.conn) != {"job": job, "input": snapshot_digest}:
                    raise ValueError("unexpected stream binding")
                with output.open("xb") as destination:
                    while frame := self.conn.recv_bytes(FRAME):
                        size += len(frame)
                        if size > bound:
                            raise ValueError("aggregate stream limit")
                        digest.update(frame)
                        destination.write(frame)
                reply = receive(self.conn)
            else:
                reply = receive(self.conn)
                if reply.get("rejected"):
                    raise ValueError("snapshot verification rejected")
                with output.open("rb") as source:
                    while frame := source.read(FRAME):
                        size += len(frame)
                        if size > bound:
                            raise ValueError("oversized result file")
                        digest.update(frame)
            validate(reply, job, snapshot_digest, digest.hexdigest(), size, bound)
            complete = True
            return reply | {"total_s": time.perf_counter() - start, "parent": windows_memory()}
        finally:
            if not (keep and complete):
                output.unlink(missing_ok=True)

    def close(self, force=False):
        if self.process.is_alive() and not force:
            try:
                send(self.conn, {})
            except OSError:
                pass
            self.process.join(10)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(10)
        self.conn.close()
        if self.process.is_alive():
            raise RuntimeError("worker failed to join")
        return self.process.exitcode


def sample_private_memory(peers, output, stop):
    def process_bytes(handle):
        info = Memory()
        info.cb = ctypes.sizeof(info)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(handle), ctypes.byref(info), info.cb
        ):
            raise ctypes.WinError()
        return info.private_bytes

    while not stop.is_set():
        workers = [process_bytes(peer.process.sentinel) for peer in peers]
        parent = process_bytes(-1)
        row = {
            "utc": datetime.now(timezone.utc).isoformat(),
            "monotonic": time.monotonic(),
            "parent": parent,
            "workers": workers,
            "sum": parent + sum(workers),
            "count": len(workers),
        }
        output.write(json.dumps(row) + "\n")
        output.flush()
        stop.wait(1)


def soak(root, seconds, sample_path=None):
    path = root / "wide.csv"
    fixture = write_fixture(path, CAP, "wide")
    emit(event="start", fixture=fixture, conditions=conditions())
    peers = []
    stop = threading.Event()
    samples = ThreadPoolExecutor(max_workers=1) if sample_path else None
    output = None
    sampler = None
    try:
        for _ in range(2):
            peers.append(Worker(root, "spill"))
        emit(event="ready", seconds=[peer.ready_s for peer in peers])
        if samples is not None:
            output = sample_path.open("x", encoding="utf-8")
            sampler = samples.submit(sample_private_memory, peers, output, stop)
        started = time.monotonic()
        cycle = 0
        expected = None
        with ThreadPoolExecutor(max_workers=2) as threads:
            while time.monotonic() - started < seconds or cycle < 20:
                cycle += 1
                jobs = [
                    threads.submit(peer.work, path, f"soak-{cycle}-{i}", fixture["sha256"])
                    for i, peer in enumerate(peers)
                ]
                completed = [job.result(timeout=120) for job in jobs]
                expected = expected or completed[0]["sha256"]
                assert all(item["sha256"] == expected for item in completed)
                assert not list(root.glob("*.profile"))
                emit(
                    event="cycle",
                    number=cycle,
                    elapsed_s=time.monotonic() - started,
                    workers=completed,
                    parent=windows_memory(),
                    aggregate_private=sum(
                        item["released_memory"]["private_bytes"] for item in completed
                    )
                    + windows_memory()["private_bytes"],
                )
                time.sleep(2)
        emit(event="complete", seconds=time.monotonic() - started, cycles=cycle)
    finally:
        stop.set()
        if samples is not None:
            samples.shutdown()
        if output is not None:
            output.close()
        emit(
            event="joined",
            status=[peer.close() for peer in peers],
            remaining_results=len(list(root.glob("*.profile"))),
            conditions=conditions(),
        )
        if sampler is not None:
            sampler.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--soak-seconds", type=int, default=1800)
    parser.add_argument("--samples", type=Path, help="optional per-second private-memory JSONL")
    parser.add_argument(
        "--keep-awake",
        action="store_true",
        help="prevent automatic system sleep during this benchmark",
    )
    options = parser.parse_args()
    system_required = 0x80000001
    continuous = 0x80000000
    if options.keep_awake:
        if not ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(system_required)):
            raise ctypes.WinError()
    try:
        with TemporaryDirectory(prefix="mlw-transport-probe-") as temporary:
            soak(Path(temporary), options.soak_seconds, options.samples)
    finally:
        if options.keep_awake:
            ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(continuous))
