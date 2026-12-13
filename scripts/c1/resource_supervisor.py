"""Disposable Windows Job Object qualification. No OS policy changes."""

import _winapi
import ctypes as c
import json
import subprocess
import sys
import time
from ctypes import wintypes as w
from pathlib import Path

import psutil

MIB = 1024 * 1024
CAP = 768 * MIB
OUT = Path(".cache/c1/resource-matched")
SOURCE = Path(__file__).with_name("resource_worker.py").resolve()
MODELS = {
    "fp32": Path(".cache/c1/model/onnx/model.onnx"),
    "int8": Path(".cache/c1/weights-int8.onnx"),
}
K = c.WinDLL("kernel32", use_last_error=True)


class Basic(c.Structure):
    _fields_ = [
        ("time", c.c_int64 * 2),
        ("flags", w.DWORD),
        ("min", c.c_size_t),
        ("max", c.c_size_t),
        ("processes", w.DWORD),
        ("affinity", c.c_size_t),
        ("priority", w.DWORD),
        ("scheduling", w.DWORD),
    ]


class Limits(c.Structure):
    _fields_ = [
        ("basic", Basic),
        ("io", c.c_uint64 * 6),
        ("process_memory", c.c_size_t),
        ("job_memory", c.c_size_t),
        ("peak_process", c.c_size_t),
        ("peak_job", c.c_size_t),
    ]


class Accounting(c.Structure):
    _fields_ = [
        ("time", c.c_int64 * 4),
        ("faults", w.DWORD),
        ("total", w.DWORD),
        ("active", w.DWORD),
        ("terminated", w.DWORD),
    ]


K.CreateJobObjectW.argtypes = (c.c_void_p, w.LPCWSTR)
K.CreateJobObjectW.restype = w.HANDLE
K.AssignProcessToJobObject.argtypes = (w.HANDLE, w.HANDLE)
K.SetInformationJobObject.argtypes = (w.HANDLE, c.c_int, c.c_void_p, w.DWORD)
K.QueryInformationJobObject.argtypes = (w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.c_void_p)
K.ResumeThread.argtypes = (w.HANDLE,)
K.ResumeThread.restype = w.DWORD
K.TerminateJobObject.argtypes = (w.HANDLE, w.UINT)
K.CloseHandle.argtypes = (w.HANDLE,)


def require(success):
    if not success:
        raise c.WinError(c.get_last_error())


def query(job, kind, value):
    require(K.QueryInformationJobObject(job, kind, c.byref(value), c.sizeof(value), None))
    return value


def tree(job, root_pid):
    if not query(job, 1, Accounting()).active:
        return []
    try:
        parent = psutil.Process(root_pid)
        return [parent, *parent.children(recursive=True)]
    except psutil.NoSuchProcess:
        return []


def run(mode, folder, model):
    folder.mkdir(parents=True, exist_ok=False)
    parent = psutil.Process()
    parent_start = parent.memory_info().private
    limits = Limits()
    # Leave 64 MiB of the 768 MiB envelope for the supervising process.
    limits.basic.flags = 0x2000 | 0x200 | 0x8
    limits.basic.processes = 2  # Windows virtualenv redirector plus its Python worker.
    limits.job_memory = CAP - 64 * MIB
    job = K.CreateJobObjectW(None, None)
    require(job)
    try:
        require(K.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits)))
        command = [
            sys.executable,
            "-I",
            str(SOURCE),
            mode,
            str(folder.resolve()),
            str(model.resolve()),
        ]
        hp, ht, pid, _ = _winapi.CreateProcess(
            sys.executable,
            subprocess.list2cmdline(command),
            None,
            None,
            False,
            0x00000004 | 0x08000000,
            None,
            None,
            subprocess.STARTUPINFO(),
        )
        assigned = False
        try:
            require(K.AssignProcessToJobObject(job, hp))
            assigned = True
            require(K.ResumeThread(ht) != 0xFFFFFFFF)
            start = time.monotonic()
            peak_parent_delta = 0
            sampled = 0
            observations = {}
            cancelled = False
            while query(job, 1, Accounting()).active:
                if time.monotonic() - start > 180:
                    raise TimeoutError("qualification deadline")
                current = parent.memory_info().private
                peak_parent_delta = max(peak_parent_delta, current - parent_start)
                observed = 0
                for p in tree(job, pid):
                    try:
                        observed += p.memory_info().private
                        observations[p.pid] = p.create_time()
                    except psutil.NoSuchProcess:
                        continue
                sampled = max(sampled, observed + current)
                if mode in {"cancel", "crash", "checkpoint"} and (folder / "ready").exists():
                    tree_file = folder / "tree.json"
                    if not tree_file.exists():
                        temporary = tree_file.with_suffix(".pending")
                        temporary.write_text(
                            json.dumps(
                                {
                                    "owned": observations,
                                    "supervisor": parent.pid,
                                    "created": parent.create_time(),
                                }
                            )
                        )
                        temporary.replace(tree_file)
                    if mode in {"cancel", "checkpoint"}:
                        t = time.perf_counter()
                        require(K.TerminateJobObject(job, 1))
                        cancelled = True
                        break
                time.sleep(0.02)
            deadline = time.monotonic() + 3
            while query(job, 1, Accounting()).active and time.monotonic() < deadline:
                time.sleep(0.01)
            assert query(job, 1, Accounting()).active == 0
            applied = query(job, 9, Limits())
            assert applied.job_memory == limits.job_memory
            assert applied.basic.flags == limits.basic.flags
            memory = applied.peak_job
            result = {
                "job_peak_commit": memory,
                "supervisor_baseline": parent_start,
                "supervisor_increment": peak_parent_delta,
                "full_attributable_peak_bound": memory + peak_parent_delta,
                "sampled_total_private_peak": sampled,
                "owned_identities": observations,
                "exit_code": _winapi.GetExitCodeProcess(hp),
                "elapsed_seconds": time.monotonic() - start,
                "exit_confirmed_ms": (time.perf_counter() - t) * 1000 if cancelled else None,
            }
            (folder / "boundary.json").write_text(json.dumps(result, indent=2))
            if mode == "measure":
                assert result["exit_code"] == 0 and (folder / "result.json").exists(), result
                assert result["full_attributable_peak_bound"] <= CAP
        finally:
            if assigned and query(job, 1, Accounting()).active:
                K.TerminateJobObject(job, 1)
            if not assigned:
                _winapi.TerminateProcess(hp, 1)
            _winapi.WaitForSingleObject(hp, 3000)
            _winapi.CloseHandle(ht)
            _winapi.CloseHandle(hp)
    finally:
        K.CloseHandle(job)


def crash():
    folder = OUT / "crash-confirmed"
    command = [sys.executable, "-I", str(Path(__file__).resolve()), "crash-child", str(folder)]
    with subprocess.Popen(command, creationflags=0x08000000) as supervisor:
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            try:
                receipt = json.loads((folder / "tree.json").read_text())
                ids = receipt["owned"]
                if len(ids) >= 2:
                    break
            except (FileNotFoundError, ValueError):
                pass
            if supervisor.poll() is not None:
                raise RuntimeError("Supervisor exited at startup")
            time.sleep(0.04)
        else:
            supervisor.terminate()
            raise TimeoutError("No supervised worker observed")
        # Popen points to a virtualenv redirector. Kill its verified direct child,
        # which owns the job handle, to exercise kill-on-close.
        job_owner = psutil.Process(receipt["supervisor"])
        descendants = psutil.Process(supervisor.pid).children(recursive=True)
        assert job_owner in descendants and job_owner.create_time() == receipt["created"]
        start = time.perf_counter()
        job_owner.kill()
        supervisor.wait(timeout=5)

    def still_running(pid, birth):
        try:
            return psutil.Process(int(pid)).create_time() == birth
        except psutil.NoSuchProcess:
            return False

    deadline = time.monotonic() + 3
    while any(still_running(pid, birth) for pid, birth in ids.items()):
        if time.monotonic() > deadline:
            raise TimeoutError("Owned descendants survived parent loss")
        time.sleep(0.02)
    (OUT / "crash-result.json").write_text(
        json.dumps(
            {
                "identities_checked": len(ids),
                "exit_confirmed_ms": (time.perf_counter() - start) * 1000,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["ledger"]:
        run("checkpoint", OUT / "ledger-checkpoint", MODELS["fp32"])
        run("resume", OUT / "ledger-resume", MODELS["fp32"])
        assert (OUT / "ledger-resume/recovery.json").exists()
        run("limit", OUT / "memory-limit", MODELS["fp32"])
        assert (OUT / "memory-limit/limit.json").exists()
    elif sys.argv[1:] == ["crash"]:
        crash()
    elif len(sys.argv) > 1:
        run("crash", Path(sys.argv[2]), MODELS["fp32"])
    else:
        (OUT / "broker-only-fixture.txt").write_bytes(b"synthetic broker sentinel")
        for i, name in enumerate(("fp32", "int8", "int8", "fp32"), 1):
            run("measure", OUT / f"{i}-{name}", MODELS[name])
        run("cancel", OUT / "cancel", MODELS["fp32"])
        crash()
