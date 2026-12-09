"""Explicitly instantiated Windows profile worker candidate. The API does not import it."""

from __future__ import annotations

import csv
import ctypes
import hashlib
import io
import json
import multiprocessing
import os
import re
import shutil
import stat
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from multiprocessing.connection import wait
from pathlib import Path
from threading import Condition, Event
from typing import BinaryIO
from uuid import uuid4

from ml_workspace.profile import profile_csv
from ml_workspace.profile_spill import (
    FRAME,
    WorkerIntegrityError,
    json_bytes,
    stream_profile,
    verify_spill,
    write_spill,
)
from ml_workspace.storage import MAX_UPLOAD_BYTES
from ml_workspace.workspace_lock import serve_lock

CONTROL_LIMIT = 4096
PARSER_REVISION = "csv-profile-v1"
MAX_WORKERS = 2
MIB = 1024 * 1024
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
LEASE_MARKER = b"mlw-profile-spill-v1\n"


class WorkerBusy(RuntimeError):
    status_code = 503
    retry_after = 1


class WorkerResourceError(RuntimeError):
    """The candidate cannot guarantee the examined resource budget."""


class WorkerDeadlineError(RuntimeError):
    """The candidate stopped without a verified complete response."""


@dataclass(frozen=True)
class JobIdentity:
    dataset_version: str
    digest: str

    def __post_init__(self):
        if (
            not isinstance(self.dataset_version, str)
            or not 1 <= len(self.dataset_version) <= 128
            or not isinstance(self.digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", self.digest)
        ):
            raise ValueError("Invalid profile job identity.")


@dataclass(frozen=True)
class ResourceBudget:
    memory_bytes: int
    scratch_bytes: int
    memory_headroom: int
    disk_headroom: int
    startup_s: float
    job_s: float
    drain_s: float

    def __post_init__(self):
        for value in (
            self.memory_bytes,
            self.scratch_bytes,
            self.memory_headroom,
            self.disk_headroom,
        ):
            if type(value) is not int or not 0 <= value < 2**63:
                raise ValueError("Resource budgets require nonnegative signed 64-bit byte counts.")
        for value in (self.startup_s, self.job_s, self.drain_s):
            if not 0 < value <= 3600:
                raise ValueError("Specify a positive experimental deadline up to one hour.")

    @classmethod
    def for_test(cls):
        return cls(1024 * MIB, 512 * MIB, 32 * MIB, 16 * MIB, 10, 120, 15)


@dataclass(frozen=True)
class Dimensions:
    names: tuple[str, ...]
    memory: int
    spill: int
    transfer_memory: int


@contextmanager
def pinned_read(path: Path) -> Iterator[BinaryIO]:
    """Use a Windows read handle that excludes both new writers and path replacement."""
    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel.CreateFileW
    create_file.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    )
    create_file.restype = wintypes.HANDLE
    # Open the final component itself. Directory and reparse handles are not input files.
    native = create_file(str(path), 0x80000000, 1, None, 3, 0x00200000, None)
    if native == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        descriptor = msvcrt.open_osfhandle(native, os.O_RDONLY | os.O_BINARY)
    except OSError:
        kernel.CloseHandle(wintypes.HANDLE(native))
        raise
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_file_attributes & REPARSE:
            raise WorkerIntegrityError("Expected a regular pinned profile file.")
        yield handle


class _PinnedCSV:
    """Adapt a pinned, seekable snapshot to the existing CSV reader entry point."""

    def __init__(self, handle: BinaryIO):
        self.handle = handle

    @contextmanager
    def open(self, *, encoding: str, newline: str):
        self.handle.seek(0)
        text = io.TextIOWrapper(self.handle, encoding=encoding, newline=newline)
        try:
            yield text
        finally:
            text.detach()


def dimensions(handle: BinaryIO) -> Dimensions:
    size = _snapshot_size(handle)
    try:
        with _PinnedCSV(handle).open(encoding="utf-8-sig", newline="") as source:
            names = tuple(next(csv.reader(source, strict=True)))
    except (StopIteration, UnicodeError, csv.Error) as error:
        raise WorkerIntegrityError("Snapshot header is invalid.") from error
    if not names or any(not name.strip() for name in names) or len(set(names)) != len(names):
        raise WorkerIntegrityError("Snapshot header does not contain unique column names.")
    header_utf8 = sum(len(name.encode("utf-8")) for name in names)
    count = len(names)
    # Conservative experimental limits. These are not measured Windows allocation maxima.
    memory = 96 * MIB + 16 * size + 1024 * count
    spill = 4096 + 6 * header_utf8 + 264 * count
    transfer_memory = 16 * MIB + 6 * header_utf8 + 128 * count
    return Dimensions(names, memory, spill, transfer_memory)


def _snapshot_size(handle: BinaryIO) -> int:
    size = os.fstat(handle.fileno()).st_size
    if not 0 < size <= MAX_UPLOAD_BYTES:
        raise WorkerIntegrityError("Snapshot violates the existing CSV byte limit.")
    return size


class _MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("load", ctypes.c_uint32),
        ("physical_total", ctypes.c_uint64),
        ("physical_available", ctypes.c_uint64),
        ("page_total", ctypes.c_uint64),
        ("page_available", ctypes.c_uint64),
        ("virtual_total", ctypes.c_uint64),
        ("virtual_available", ctypes.c_uint64),
        ("extended_available", ctypes.c_uint64),
    ]


def _available_memory() -> int:
    status = _MemoryStatus(size=ctypes.sizeof(_MemoryStatus))
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise WorkerResourceError("Could not inspect Windows memory headroom.")
    return min(status.physical_available, status.page_available)


def _private_bytes(process_handle=None) -> int:
    class Counters(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [
            (name, ctypes.c_size_t)
            for name in (
                "peak_working",
                "working",
                "peak_paged",
                "paged",
                "peak_nonpaged",
                "nonpaged",
                "commit",
                "peak_commit",
                "private",
            )
        ]

    counters = Counters(size=ctypes.sizeof(Counters))
    handle = ctypes.c_void_p(-1 if process_handle is None else process_handle)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.size):
        raise WorkerResourceError("Could not inspect profile process memory.")
    return counters.private


def job_limits_type():
    from ctypes import wintypes

    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("process_time", ctypes.c_int64),
            ("job_time", ctypes.c_int64),
            ("flags", wintypes.DWORD),
            ("min_working_set", ctypes.c_size_t),
            ("max_working_set", ctypes.c_size_t),
            ("active_processes", wintypes.DWORD),
            ("affinity", ctypes.c_size_t),
            ("priority", wintypes.DWORD),
            ("scheduling", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("basic", BasicLimits),
            ("io_counters", ctypes.c_uint64 * 6),
            ("process_memory", ctypes.c_size_t),
            ("job_memory", ctypes.c_size_t),
            ("peak_process_memory", ctypes.c_size_t),
            ("peak_job_memory", ctypes.c_size_t),
        ]

    return ExtendedLimits


@contextmanager
def _worker_job(
    process, memory: int, *, single_process: bool = False, max_processes=None, name=None
):
    """Windows owns the per-worker memory ceiling and reaps it on parent loss."""
    from ctypes import wintypes

    ExtendedLimits = job_limits_type()

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    kernel.SetInformationJobObject.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    )
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    job = kernel.CreateJobObjectW(None, name)
    if not job:
        raise WorkerResourceError(
            "Could not create the profile worker's Windows resource boundary."
        )
    try:
        if name is not None and ctypes.get_last_error() == 183:
            raise WorkerResourceError("The named Windows job already exists.")
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000 | 0x100  # Kill on job close and cap process memory.
        limits.process_memory = memory
        if single_process or max_processes is not None:
            limits.basic.flags |= 0x8 | 0x200  # Active-process and aggregate job commit limits.
            limits.basic.active_processes = 1 if single_process else max_processes
            limits.job_memory = memory
        if not (
            kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
            and kernel.AssignProcessToJobObject(job, process.sentinel)
        ):
            raise WorkerResourceError(
                "Could not assign the profile worker to a bounded Windows job."
            ) from ctypes.WinError(ctypes.get_last_error())
        yield job
    finally:
        kernel.CloseHandle(job)


def _send(connection, message: dict) -> None:
    binary = json_bytes(message)
    if len(binary) > CONTROL_LIMIT:
        raise WorkerIntegrityError("Profile control message exceeds its bound.")
    connection.send_bytes(binary)


def _receive(connection) -> dict:
    try:
        raw = connection.recv_bytes(CONTROL_LIMIT)
        payload = json.loads(raw)
        if type(payload) is dict and json_bytes(payload) == raw:
            return payload
    except (EOFError, OSError, ValueError, TypeError, RecursionError, UnicodeError) as error:
        raise WorkerIntegrityError("Invalid or interrupted profile worker response.") from error
    raise WorkerIntegrityError("Malformed profile worker control response.")


def _worker(connection, snapshot: Path, spill: Path, binding: dict, maximum: int):
    with connection, pinned_read(spill.parent / "lease"):
        _send(connection, {"state": "ready", **binding})
        if _receive(connection) != {"state": "start", **binding}:
            raise WorkerIntegrityError("Parent start message does not identify this job.")
        try:
            with pinned_read(snapshot) as source:
                if (
                    hashlib.file_digest(source, "sha256", _bufsize=FRAME).hexdigest()
                    != binding["digest"]
                ):
                    raise WorkerIntegrityError("Profile snapshot digest does not match.")
                profile = profile_csv(_PinnedCSV(source))
                with spill.open("xb") as target:
                    length, digest = write_spill(target, profile, maximum)
            _send(connection, {"state": "complete", **binding, "length": length, "payload": digest})
        except OSError as error:
            _send(connection, {"state": "resource", **binding, "errno": error.errno})
        except (WorkerIntegrityError, csv.Error, ValueError, StopIteration):
            _send(connection, {"state": "invalid", **binding})


class _WorkerSlot:
    def __init__(self, supervisor: ProfileSupervisor):
        self.supervisor = supervisor
        self.memory = 0
        self.unsafe = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if not self.unsafe:
            owner = self.supervisor
            with owner.changed:
                owner._worker_count -= 1
                owner._reserved_memory -= self.memory
                owner.changed.notify_all()


class VerifiedProfile:
    """An independently validated, still-pinned spill plus its disk reservation."""

    def __init__(self, handle, names, length, cleanup):
        self._handle = handle
        self._names = names
        self.length = length
        self._cleanup = cleanup
        self._started = False

    def chunks(self) -> Iterator[bytes]:
        if self._started or self._cleanup is None:
            raise RuntimeError("A verified profile is a single open response stream.")
        self._started = True
        for part in stream_profile(self._handle, len(self._names), self._names):
            for start in range(0, len(part), FRAME):
                yield part[start : start + FRAME]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self._cleanup is not None:
            cleanup, self._cleanup = self._cleanup, None
            cleanup()


class ProfileSupervisor:
    """Synchronous candidate for controlled callers that own the workspace lock."""

    def __init__(self, scratch: Path, budget: ResourceBudget):
        if os.name != "nt":
            raise RuntimeError("The profile worker candidate currently supports Windows only.")
        self.scratch = scratch.absolute()
        self.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.scratch.lstat().st_file_attributes & REPARSE:
            raise WorkerIntegrityError("Worker scratch must be a regular private directory.")
        with serve_lock(self.scratch):
            self._reap_orphans()
            self.session = self.scratch / ("candidate-" + uuid4().hex)
            self.session.mkdir(mode=0o700)
            marker = self.session / "lease"
            with marker.open("xb") as file:
                file.write(LEASE_MARKER)
            self._lease = pinned_read(marker)
            self._lease.__enter__()
        self.budget = budget
        self.spawn = multiprocessing.get_context("spawn")
        self.changed = Condition()
        self._worker_count = self._transfer_count = self._reserved_memory = self._reserved_disk = 0
        self._closing = False
        self._abort = Event()
        self._generation = 0

    def _reap_orphans(self):
        for session in self.scratch.iterdir():
            if not re.fullmatch(r"candidate-[0-9a-f]{32}", session.name):
                continue
            info = session.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_file_attributes & REPARSE:
                continue
            marker = session / "lease"
            try:
                with pinned_read(marker) as lease:
                    if lease.read(len(LEASE_MARKER) + 1) != LEASE_MARKER:
                        continue
                spills = [entry for entry in session.iterdir() if entry != marker]
                if any(
                    not re.fullmatch(r"[0-9a-f]{32}\.profile", entry.name)
                    or entry.lstat().st_file_attributes & REPARSE
                    or not entry.is_file()
                    or entry.stat().st_nlink != 1
                    for entry in spills
                ):
                    continue
                # Removing the marker first arbitrates against all live pinned readers.
                # An unscheduled child cannot start work after losing this marker.
                marker.unlink()
            except (PermissionError, FileNotFoundError, WorkerIntegrityError):
                continue
            for entry in spills:
                entry.unlink()
            session.rmdir()

    @property
    def active_workers(self) -> int:
        with self.changed:
            return self._worker_count

    @property
    def active_transfers(self) -> int:
        with self.changed:
            return self._transfer_count

    def admit(self):
        with self.changed:
            if self._closing or self._worker_count >= MAX_WORKERS:
                raise WorkerBusy("Profile workers are busy. Try again shortly.")
            self._worker_count += 1
            return _WorkerSlot(self)

    def _reserve_memory(self, requested: int, slot: _WorkerSlot):
        memory = self._reserved_memory + requested - slot.memory
        if (
            memory + _private_bytes() > self.budget.memory_bytes
            or memory + self.budget.memory_headroom > _available_memory()
        ):
            raise WorkerResourceError("Profile memory is insufficient. Try again.")
        self._reserved_memory = memory
        slot.memory = requested

    def _reserve(self, shape: Dimensions, slot: _WorkerSlot) -> int:
        with self.changed:
            disk = self._reserved_disk + shape.spill
            if (
                disk > self.budget.scratch_bytes
                or disk + self.budget.disk_headroom > shutil.disk_usage(self.session).free
            ):
                raise WorkerResourceError("Profile scratch space is insufficient. Try again.")
            self._reserve_memory(shape.memory, slot)
            self._reserved_disk = disk
            self._transfer_count += 1
            self._generation += 1
            return self._generation

    def profile(self, snapshot: Path, identity: JobIdentity) -> VerifiedProfile:
        with self.admit() as slot, pinned_read(snapshot.absolute()) as pin:
            # The preflight also allocates the header list and uniqueness set. Charge
            # it before CSV parsing, then refine using measured header dimensions.
            with self.changed:
                self._reserve_memory(96 * MIB + 16 * _snapshot_size(pin), slot)
            shape = dimensions(pin)
            generation = self._reserve(shape, slot)
            job_id = uuid4().hex
            path = self.session / (job_id + ".profile")
            bound = {
                "job": job_id,
                "dataset_version": identity.dataset_version,
                "digest": identity.digest,
                "generation": generation,
                "parser": PARSER_REVISION,
            }
            try:
                reply = self._run(snapshot.absolute(), path, bound, shape, slot)
                output = pinned_read(path)
                handle = output.__enter__()
                try:
                    if os.fstat(handle.fileno()).st_nlink != 1:
                        raise WorkerIntegrityError(
                            "Profile spill unexpectedly has another file link."
                        )
                    length = verify_spill(
                        handle,
                        declared_size=reply["length"],
                        declared_digest=reply["payload"],
                        maximum=shape.spill,
                        names=shape.names,
                    )
                except BaseException:
                    output.__exit__(None, None, None)
                    raise
            except BaseException:
                if not slot.unsafe:
                    self._release(path, shape.spill)
                raise
            slot.memory -= shape.transfer_memory

        def cleanup():
            output.__exit__(None, None, None)
            self._release(path, shape.spill, shape.transfer_memory)

        return VerifiedProfile(handle, shape.names, length, cleanup)

    def _release(self, path: Path, bytes_reserved: int, memory_reserved: int = 0):
        path.unlink(missing_ok=True)
        with self.changed:
            self._reserved_disk -= bytes_reserved
            self._reserved_memory -= memory_reserved
            self._transfer_count -= 1
            self.changed.notify_all()

    def _wait(self, receiver, process, timeout: float, memory: int):
        deadline = time.monotonic() + timeout
        while not self._abort.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            if wait([receiver], min(0.05, remaining)) and time.monotonic() < deadline:
                return _receive(receiver)
            if not process.is_alive():
                raise WorkerIntegrityError("Profile worker exited before the required response.")
            if _private_bytes(process.sentinel) > memory:
                raise WorkerResourceError("Profile worker exceeded its private memory reservation.")
        raise WorkerDeadlineError("Profile worker exceeded the candidate deadline or was stopped.")

    def _run(self, snapshot, spill, binding, shape, slot):
        connection, child = self.spawn.Pipe()
        process = self.spawn.Process(
            target=_worker, args=(child, snapshot, spill, binding, shape.spill), daemon=True
        )
        try:
            process.start()
            child.close()
            with _worker_job(process, shape.memory):
                return self._finish_job(connection, process, binding, shape)
        finally:
            child.close()
            connection.close()
            if process.pid is not None and process.is_alive():
                process.terminate()
                process.join(self.budget.drain_s)
                if process.is_alive():
                    slot.unsafe = True
                    with self.changed:
                        self._closing = True
                    raise WorkerDeadlineError(
                        "Profile worker could not be reaped. Operator recovery is required."
                    )
            process.close()

    def _finish_job(self, connection, process, binding, shape):
        ready = self._wait(connection, process, self.budget.startup_s, shape.memory)
        if ready != {"state": "ready", **binding}:
            raise WorkerIntegrityError("Profile worker readiness does not match this job.")
        _send(connection, {"state": "start", **binding})
        reply = self._wait(connection, process, self.budget.job_s, shape.memory)
        if any(
            type(reply.get(field)) is not type(value) or reply[field] != value
            for field, value in binding.items()
        ):
            raise WorkerIntegrityError("Profile completion does not match this job.")
        if reply.get("state") == "resource" and set(reply) == {*binding, "state", "errno"}:
            raise WorkerResourceError("Worker could not read or stage the profile.")
        if reply.get("state") != "complete" or set(reply) != {
            *binding,
            "state",
            "length",
            "payload",
        }:
            raise WorkerIntegrityError("Worker could not produce an exact profile.")
        process.join(min(self.budget.drain_s, 1))
        if process.exitcode != 0:
            raise WorkerIntegrityError("Profile worker did not exit normally after completion.")
        if wait([connection], 0):
            try:
                connection.recv_bytes(CONTROL_LIMIT)
            except EOFError:
                pass
            else:
                raise WorkerIntegrityError("Profile worker sent a duplicate completion.")
        return reply

    def close(self):
        with self.changed:
            self._closing = True
            drained = self.changed.wait_for(
                lambda: not self._worker_count and not self._transfer_count,
                timeout=self.budget.drain_s,
            )
            if not drained:
                self._abort.set()
                drained = self.changed.wait_for(
                    lambda: not self._worker_count and not self._transfer_count,
                    timeout=self.budget.drain_s,
                )
            if not drained:
                raise WorkerDeadlineError("Active worker or transfer still owns its resources.")
        with serve_lock(self.scratch):
            self._lease.__exit__(None, None, None)
            (self.session / "lease").unlink()
            self.session.rmdir()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
