"""Windows ownership checks for the dedicated inference process tree."""

import ctypes
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from ctypes import wintypes
from pathlib import Path
from types import SimpleNamespace

from ml_workspace.profile_worker import _worker_job, job_limits_type

MEMORY = 12 * 1024**3
PROCESSES = 8
LAUNCHER = """
import subprocess, sys
if sys.stdin.buffer.read(1) != b'1':
    raise SystemExit(2)
raise SystemExit(subprocess.call([sys.argv[1], 'serve'], stdin=subprocess.DEVNULL))
"""


def api():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenJobObjectW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.OpenJobObjectW.restype = wintypes.HANDLE
    kernel.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.QueryInformationJobObject.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_void_p,
    )
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.IsProcessInJob.argtypes = (wintypes.HANDLE, wintypes.HANDLE, ctypes.c_void_p)
    return kernel


class Accounting(ctypes.Structure):
    _fields_ = [
        ("times", ctypes.c_int64 * 4),
        ("faults", wintypes.DWORD),
        ("total", wintypes.DWORD),
        ("active", wintypes.DWORD),
        ("terminated", wintypes.DWORD),
    ]


def active(kernel, handle):
    data = Accounting()
    if not kernel.QueryInformationJobObject(
        handle, 1, ctypes.byref(data), ctypes.sizeof(data), None
    ):
        raise OSError("Could not verify dedicated runtime exit.")
    return data.active


def name_for(operation):
    return "Local\\MLW-Ollama-" + operation


def exited(operation):
    if sys.platform != "win32":
        return False
    kernel = api()
    handle = kernel.OpenJobObjectW(4, False, name_for(operation))
    if not handle:
        return ctypes.get_last_error() == 2
    try:
        return active(kernel, handle) == 0
    finally:
        kernel.CloseHandle(handle)


def owns_listener(handle, port, expected_executable):
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    code = (
        f"$items = @(Get-NetTCPConnection -State Listen -LocalPort {int(port)} "
        "-ErrorAction SilentlyContinue);"
        "foreach ($item in $items) { $p = Get-Process -Id $item.OwningProcess -ErrorAction Stop;"
        "[pscustomobject]@{address=$item.LocalAddress;pid=$p.Id;path=$p.Path} "
        "| ConvertTo-Json -Compress }"
    )
    result = subprocess.run(
        [str(powershell), "-NoProfile", "-NonInteractive", "-Command", code],
        capture_output=True,
        check=True,
        timeout=6,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if not result.stdout.strip():
        return False
    records = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    if len(records) != 1 or records[0]["address"] != "127.0.0.1":
        raise RuntimeError("Dedicated runtime port is occupied or bound beyond loopback.")
    record = records[0]
    if not record["path"] or Path(record["path"]).resolve() != expected_executable:
        raise RuntimeError("Dedicated runtime listener executable did not verify.")
    kernel = api()
    process = kernel.OpenProcess(0x1000, False, record["pid"])
    if not process:
        raise RuntimeError("Dedicated runtime listener could not be inspected.")
    try:
        member = wintypes.BOOL()
        if not kernel.IsProcessInJob(process, handle, ctypes.byref(member)) or not member.value:
            raise RuntimeError("Dedicated runtime listener is not owned by this experiment.")
    finally:
        kernel.CloseHandle(process)
    return True


@contextmanager
def process_tree(executable, env, operation):
    if sys.platform != "win32":
        raise RuntimeError("The dedicated runtime requires Windows.")
    process = subprocess.Popen(
        [sys._base_executable, "-I", "-c", LAUNCHER, str(executable)],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        with _worker_job(
            SimpleNamespace(sentinel=int(process._handle)),
            MEMORY,
            name=name_for(operation),
            max_processes=PROCESSES,
        ) as handle:
            try:
                process.stdin.write(b"1")
                process.stdin.close()
                yield process, handle
            finally:
                kernel = api()
                if active(kernel, handle):
                    if not kernel.TerminateJobObject(handle, 1) and active(kernel, handle):
                        raise OSError("Dedicated runtime process tree could not be stopped.")
                deadline = time.monotonic() + 10
                while active(kernel, handle):
                    if time.monotonic() >= deadline:
                        raise OSError("Dedicated runtime process termination is unconfirmed.")
                    time.sleep(0.025)
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)
        process.stdout.close()
        process.stdin.close()


def stop(operation):
    if sys.platform != "win32":
        return
    kernel = api()
    handle = kernel.OpenJobObjectW(4 | 8, False, name_for(operation))
    if handle:
        try:
            if active(kernel, handle):
                kernel.TerminateJobObject(handle, 1)
        finally:
            kernel.CloseHandle(handle)


def job_metrics(operation):
    kernel = api()
    handle = kernel.OpenJobObjectW(4, False, name_for(operation))
    if not handle:
        raise OSError("Cannot read accounting for the dedicated runtime.")
    try:
        accounting = Accounting()
        limits = job_limits_type()()
        for kind, value in ((1, accounting), (9, limits)):
            if not kernel.QueryInformationJobObject(
                handle, kind, ctypes.byref(value), ctypes.sizeof(value), None
            ):
                raise OSError("Cannot read dedicated runtime resource observations.")
        return {
            "user_cpu_seconds": accounting.times[0] / 10_000_000,
            "kernel_cpu_seconds": accounting.times[1] / 10_000_000,
            "peak_job_commit_bytes": limits.peak_job_memory,
            "processes_started": accounting.total,
            "active_processes": accounting.active,
        }
    finally:
        kernel.CloseHandle(handle)
