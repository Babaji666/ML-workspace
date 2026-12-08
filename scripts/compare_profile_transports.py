"""Compare bounded profile transports and exercise their failure boundaries."""

import argparse
import csv
import hashlib
import json
import shutil
import time
import tracemalloc
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import CAP, emit
from measure_profile_transport import CONTROL, FRAME, Worker, digest_file, receive, send, validate
from measure_retention import windows_memory
from measure_worker_envelope import crash_check
from qualify_scheduling import conditions

from ml_workspace import profile
from ml_workspace.storage import BlobStore


def fixtures(root, extreme, smoke):
    cases = [
        ("many", 16_000, 0),
        ("more", 250_000, 0),
        ("field-limit", 48, csv.field_size_limit()),
    ]
    if extreme:
        cases.append(("field-limit-near-cap", 796, csv.field_size_limit()))
    for name, columns, width in cases[:1] if smoke else cases:
        path = root / (name + ".csv")
        with path.open("w", encoding="utf-8", newline="") as file:
            for i in range(columns):
                if i:
                    file.write(",")
                label = f"measurement_{i:06}"
                file.write(label + (chr(1) * (width - len(label)) if width else ""))
            file.write("\n")
            file.write(("1," * (columns - 1)) + "1\n")
        assert path.stat().st_size <= CAP
        BlobStore._validate_csv(path)
        yield name, path, columns, width


def verify_faults(root, path, source_digest):
    first = Worker(root, "spill")
    try:
        good = first.work(path, "correct", source_digest)
        canonical = json.dumps(
            profile.profile_csv(path), ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
        assert hashlib.sha256(canonical).hexdigest() == good["sha256"]
        for case, observed_job, observed_input, payload, limit in [
            ("duplicate-or-late", "next-request", source_digest, canonical, len(canonical)),
            ("wrong-snapshot", "correct", "0" * 64, canonical, len(canonical)),
            ("corruption", "correct", source_digest, canonical[:-1] + b"!", len(canonical)),
            ("truncation", "correct", source_digest, canonical[:-31], len(canonical)),
            ("oversized-total", "correct", source_digest, canonical, len(canonical) - 1),
        ]:
            tampered = root / "fault.profile"
            tampered.write_bytes(payload)
            try:
                validate(
                    good,
                    observed_job,
                    observed_input,
                    digest_file(tampered),
                    tampered.stat().st_size,
                    limit,
                )
            except ValueError:
                emit(event="rejected", case=case)
            else:
                raise AssertionError(f"unverified completion accepted: {case}")
            finally:
                tampered.unlink()
        send(
            first.conn,
            {
                "job": "mismatch",
                "input": path.name,
                "digest": "0" * 64,
                "bound": 4096 + 320 * path.stat().st_size,
            },
        )
        assert receive(first.conn) == {"rejected": "input digest"}
        emit(event="rejected", case="input corruption")
        kill = time.perf_counter()
        send(
            first.conn,
            {
                "job": "deadline",
                "input": path.name,
                "digest": source_digest,
                "bound": 4096 + 320 * path.stat().st_size,
            },
        )
        assert not first.conn.poll(0.001)
        status = first.close(force=True)
        emit(event="terminated_and_joined", seconds=time.perf_counter() - kill, status=status)
    finally:
        if not first.conn.closed:
            first.close(force=True)
        (root / "deadline.profile").unlink(missing_ok=True)
    second = Worker(root, "pipe")
    try:
        assert second.work(path, "replacement", source_digest)["sha256"] == good["sha256"]
        emit(event="replacement", ready_s=second.ready_s)
    finally:
        second.close()
    assert not list(root.glob("*.profile"))
    quota = Worker(root, "spill")
    partial = root / "over-quota.profile"
    try:
        send(
            quota.conn,
            {"job": "over-quota", "input": path.name, "digest": source_digest, "bound": FRAME},
        )
        if not quota.conn.poll(15):
            raise AssertionError("quota probe neither completed nor closed")
        try:
            receive(quota.conn)
        except EOFError:
            size = partial.stat().st_size
            assert 0 < size <= FRAME
        else:
            raise AssertionError("quota exceeded with successful worker reply")
    finally:
        status = quota.close()
        partial.unlink(missing_ok=True)
    assert status != 0 and not list(root.glob("*.profile"))
    emit(event="rejected", case="staged quota", partial_bytes=size, removed=True)

    import multiprocessing

    for bound in (FRAME, CONTROL):
        receiving, sending = multiprocessing.Pipe(duplex=False)
        try:
            # A separate trusted writer lets the receiver reject an oversize header without
            # blocking on a full anonymous pipe buffer in the current process.
            from concurrent.futures import ThreadPoolExecutor

            with ThreadPoolExecutor(max_workers=1) as executor:
                sender = executor.submit(sending.send_bytes, b"!" * (bound + 1))
                try:
                    receiving.recv_bytes(bound)
                except OSError:
                    receiving.close()
                else:
                    raise AssertionError("oversized frame was accepted")
                try:
                    sender.result(timeout=5)
                except (OSError, BrokenPipeError):
                    pass
            emit(event="rejected", case="frame bound", bound=bound)
        finally:
            receiving.close()
            sending.close()


def run(root, extreme, smoke):
    emit(event="environment", moment="start", conditions=conditions())
    assert shutil.disk_usage(root).free >= 2 * 1024**3, "fixture requires 2 GiB scratch headroom"
    first_path = None
    for fixture, path, columns, width in fixtures(root, extreme, smoke):
        first_path = first_path or path
        input_digest = digest_file(path)
        hashes = set()
        for mode in ("pipe", "spill"):
            peer = Worker(root, mode)
            try:
                for repetition in range(2):
                    answer = peer.work(path, f"{fixture}-{mode}-{repetition}", input_digest)
                    hashes.add((answer["sha256"], answer["size"]))
                    emit(
                        event="transport",
                        fixture=fixture,
                        bytes=path.stat().st_size,
                        columns=columns,
                        max_field_chars=width,
                        mode=mode,
                        repetition=repetition,
                        ready_s=peer.ready_s,
                        **answer,
                    )
            finally:
                assert peer.close() == 0
        assert len(hashes) == 1
        if fixture == "more":
            peer = Worker(root, "spill", trace=True)
            try:
                emit(
                    event="phase_memory",
                    fixture=fixture,
                    **peer.work(path, "phase-memory", input_digest),
                )
            finally:
                assert peer.close() == 0
            result = profile.profile_csv(path)
            before = windows_memory()
            tracemalloc.start()
            started = time.perf_counter()
            encoded = json.dumps(
                result, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode()
            emit(
                event="whole_buffer_reference",
                fixture=fixture,
                bytes=len(encoded),
                elapsed_s=time.perf_counter() - started,
                parent_before=before,
                parent_after=windows_memory(),
                encoding_traced=tracemalloc.get_traced_memory(),
            )
            assert (hashlib.sha256(encoded).hexdigest(), len(encoded)) in hashes
            tracemalloc.stop()
            del result, encoded
        if path != first_path:
            path.unlink()
    verify_faults(root, first_path, digest_file(first_path))
    crash_check()
    assert not list(root.glob("*.profile"))
    emit(event="environment", moment="end", conditions=conditions())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--extreme", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="mlw-result-matrix-") as temporary:
        run(Path(temporary), args.extreme, args.smoke)
