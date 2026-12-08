"""Timed Windows qualification of the installed, deliberately inactive worker candidate."""

import argparse
import ctypes
import hashlib
import importlib.metadata
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from compare_profile_transports import fixtures
from measure_attribution import CAP, emit, write_fixture
from qualify_scheduling import conditions

from ml_workspace import profile_worker as candidate
from ml_workspace.profile import profile_csv
from ml_workspace.profile_spill import json_bytes


class _PowerStatus(ctypes.Structure):
    _fields_ = [
        ("ac", ctypes.c_ubyte),
        ("flags", ctypes.c_ubyte),
        ("charge", ctypes.c_ubyte),
        ("system_status", ctypes.c_ubyte),
        ("remaining", ctypes.c_uint32),
        ("lifetime", ctypes.c_uint32),
    ]


def ac_status():
    status = _PowerStatus()
    return status.ac if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)) else 255


def qualify_large_result(root: Path):
    expected = (626_019_156, "d9efce71bd5b937761ee053ebe7c1618d1bdf5a4175e3a8672f77fc5700b7098")
    for name, path, columns, width in fixtures(root, extreme=True, smoke=False):
        if name != "field-limit-near-cap":
            path.unlink()
            continue
        with path.open("rb") as input_file:
            digest = hashlib.file_digest(input_file, "sha256").hexdigest()
        budget = candidate.ResourceBudget(
            5 * 1024**3, 1024**3, 128 * candidate.MIB, 256 * candidate.MIB, 10, 120, 15
        )
        started = time.perf_counter()
        with candidate.ProfileSupervisor(root / "scratch", budget) as supervisor:
            with supervisor.profile(path, candidate.JobIdentity(name, digest)) as result:
                answer = hashlib.sha256()
                count = 0
                for part in result.chunks():
                    answer.update(part)
                    count += len(part)
                assert count == result.length
        assert (count, answer.hexdigest()) == expected
        emit(
            event="large_exact_result",
            columns=columns,
            max_field_chars=width,
            input_bytes=path.stat().st_size,
            bytes=count,
            sha256=answer.hexdigest(),
            wall_s=time.perf_counter() - started,
            conditions=conditions(),
        )


def qualify(root: Path, seconds: int):
    path = root / "wide.csv"
    fixture = write_fixture(path, CAP, "wide")
    reference = json_bytes(profile_csv(path))
    expected = hashlib.sha256(reference).hexdigest()
    identity = candidate.JobIdentity("packaged-near-limit", fixture["sha256"])
    budget = candidate.ResourceBudget(
        memory_bytes=5 * 1024**3,
        scratch_bytes=512 * candidate.MIB,
        memory_headroom=128 * candidate.MIB,
        disk_headroom=256 * candidate.MIB,
        startup_s=10,
        job_s=120,
        drain_s=15,
    )
    emit(
        event="begin",
        conditions=conditions(),
        package=importlib.metadata.version("ml-workspace-local"),
        python=sys.executable,
        source_sha256=hashlib.sha256(Path(candidate.__file__).read_bytes()).hexdigest(),
        fixture=fixture,
        reference_bytes=len(reference),
        reference_sha256=expected,
    )
    children = set()
    locked = threading.Lock()
    finish = threading.Event()
    native_job = candidate._worker_job

    @contextmanager
    def observed_job(process, memory):
        with native_job(process, memory):
            with locked:
                children.add(process.sentinel)
            try:
                yield
            finally:
                with locked:
                    children.discard(process.sentinel)

    def sample():
        while not finish.is_set():
            with locked:
                child_memory = []
                for child in children:
                    try:
                        child_memory.append(candidate._private_bytes(child))
                    except candidate.WorkerResourceError:
                        # A completed worker may exit before its job context is closed.
                        continue
            parent = candidate._private_bytes()
            emit(
                event="memory",
                monotonic=time.monotonic(),
                utc=datetime.now(timezone.utc).isoformat(),
                parent=parent,
                workers=child_memory,
                aggregate=parent + sum(child_memory),
                ac=ac_status(),
            )
            finish.wait(1)

    def run(supervisor, abandon=False):
        start = time.monotonic()
        with supervisor.profile(path, identity) as result:
            if abandon:
                with_reader = result.chunks()
                assert next(with_reader)
                with_reader.close()
                return {"abandoned_transfer": True, "seconds": time.monotonic() - start}
            digest = hashlib.sha256()
            length = 0
            for block in result.chunks():
                digest.update(block)
                length += len(block)
            assert (digest.hexdigest(), length) == (expected, len(reference))
        return {"sha256": digest.hexdigest(), "bytes": length, "seconds": time.monotonic() - start}

    candidate._worker_job = observed_job
    try:
        with candidate.ProfileSupervisor(root / "scratch", budget) as supervisor:
            sampler = threading.Thread(target=sample)
            sampler.start()
            started = time.monotonic()
            number = 0
            attempts = 0
            try:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    while number < 20 or time.monotonic() - started < seconds:
                        if time.monotonic() - started > seconds + 600:
                            raise RuntimeError(
                                "Insufficient completed pairs in the operating window."
                            )
                        attempts += 1
                        jobs = [pool.submit(run, supervisor) for _ in range(2)]
                        results = []
                        refusals = []
                        for job in jobs:
                            try:
                                results.append(job.result())
                            except candidate.WorkerResourceError as error:
                                refusals.append(str(error))
                        assert supervisor.active_workers == supervisor.active_transfers == 0
                        assert not list(supervisor.session.glob("*.profile"))
                        if refusals:
                            emit(
                                event="resource_refusal",
                                attempt=attempts,
                                elapsed=time.monotonic() - started,
                                available_memory=candidate._available_memory(),
                                refusals=refusals,
                                completed=results,
                            )
                            finish.wait(1)
                            continue
                        number += 1
                        emit(
                            event="pair",
                            number=number,
                            attempt=attempts,
                            monotonic=time.monotonic(),
                            elapsed=time.monotonic() - started,
                            results=results,
                        )
                        if number % 10 == 0:
                            try:
                                supervisor.profile(
                                    path, candidate.JobIdentity(identity.dataset_version, "0" * 64)
                                )
                            except candidate.WorkerIntegrityError:
                                emit(event="wrong_digest_rejected", pair=number)
                            else:
                                raise AssertionError("Worker accepted incorrect snapshot digest.")
                            emit(
                                event="transfer_closed",
                                pair=number,
                                **run(supervisor, abandon=True),
                            )
                            assert supervisor.active_workers == supervisor.active_transfers == 0
                            assert not list(supervisor.session.glob("*.profile"))
            finally:
                finish.set()
                sampler.join()
            emit(
                event="complete",
                pairs=number,
                attempts=attempts,
                elapsed=time.monotonic() - started,
            )
        assert not list((root / "scratch").glob("candidate-*"))
        emit(event="joined", conditions=conditions(), remaining_sessions=0)
    finally:
        candidate._worker_job = native_job


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--seconds", type=int, default=1900)
    options.add_argument("--large-result", action="store_true")
    args = options.parse_args()
    if not ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000001)):
        raise ctypes.WinError()
    try:
        with TemporaryDirectory(prefix="mlw-packaged-profile-") as directory:
            if args.large_result:
                qualify_large_result(Path(directory))
            else:
                qualify(Path(directory), args.seconds)
    finally:
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000000))
