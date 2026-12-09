"""Test disposable AppContainer identity and Job Object admission without filtering changes."""

import argparse
import ctypes as ct
import os
import shutil
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from ctypes import wintypes as wt
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from ml_workspace.llm_windows import active, api
from ml_workspace.profile_worker import _worker_job

CREATE_SUSPENDED = 0x4
EXTENDED_STARTUPINFO_PRESENT = 0x80000
CREATE_NO_WINDOW = 0x08000000
SECURITY_CAPABILITIES_ATTRIBUTE = 0x00020009


class SecurityCapabilities(ct.Structure):
    _fields_ = [
        ("sid", ct.c_void_p),
        ("capabilities", ct.c_void_p),
        ("count", wt.DWORD),
        ("reserved", wt.DWORD),
    ]


class StartupInfo(ct.Structure):
    _fields_ = [
        ("size", wt.DWORD),
        ("reserved", wt.LPWSTR),
        ("desktop", wt.LPWSTR),
        ("title", wt.LPWSTR),
        *[
            (name, wt.DWORD)
            for name in ("x", "y", "width", "height", "columns", "rows", "fill", "flags")
        ],
        ("show", wt.WORD),
        ("reserved_size", wt.WORD),
        ("reserved_bytes", ct.c_void_p),
        ("stdin", wt.HANDLE),
        ("stdout", wt.HANDLE),
        ("stderr", wt.HANDLE),
    ]


class StartupInfoEx(ct.Structure):
    _fields_ = [("info", StartupInfo), ("attributes", ct.c_void_p)]


class ProcessInfo(ct.Structure):
    _fields_ = [("process", wt.HANDLE), ("thread", wt.HANDLE), ("pid", wt.DWORD), ("tid", wt.DWORD)]


def library(name, prototypes):
    dll = ct.WinDLL(name, use_last_error=True)
    for symbol, restype, argtypes in prototypes:
        function = getattr(dll, symbol)
        function.restype = restype
        function.argtypes = argtypes
    return dll


def checked(success):
    if not success:
        raise ct.WinError(ct.get_last_error())


def hresult(status):
    if status < 0:
        raise OSError(
            f"AppContainer profile operation failed (HRESULT 0x{status & 0xFFFFFFFF:08x})."
        )


def check_token(advapi, kernel, process, expected_sid):
    token = wt.HANDLE()
    checked(advapi.OpenProcessToken(process, 8, ct.byref(token)))
    try:
        size = wt.DWORD()
        advapi.GetTokenInformation(token, 31, None, 0, ct.byref(size))
        if not size.value or size.value > 4096:
            raise RuntimeError("Unexpected AppContainer token size.")
        buffer = ct.create_string_buffer(size.value)
        checked(advapi.GetTokenInformation(token, 31, buffer, size, ct.byref(size)))
        sid = ct.cast(buffer, ct.POINTER(ct.c_void_p))[0]
        checked(bool(sid) and advapi.EqualSid(sid, expected_sid))

        advapi.GetTokenInformation(token, 30, None, 0, ct.byref(size))
        if not size.value or size.value > 4096:
            raise RuntimeError("Unexpected AppContainer capability size.")
        buffer = ct.create_string_buffer(size.value)
        checked(advapi.GetTokenInformation(token, 30, buffer, size, ct.byref(size)))
        count = ct.cast(buffer, ct.POINTER(wt.DWORD))[0]
        if count:
            raise RuntimeError(f"Expected zero capabilities, saw {count}.")
    finally:
        kernel.CloseHandle(token)


@contextmanager
def suspended_job(sid, kernel, advapi, exe, arguments, *, env=None, job_name=None):
    length = ct.c_size_t()
    kernel.InitializeProcThreadAttributeList(None, 1, 0, ct.byref(length))
    if not 1 <= length.value <= 16384:
        raise RuntimeError("Unexpected process attribute list size.")
    attributes = ct.create_string_buffer(length.value)
    checked(kernel.InitializeProcThreadAttributeList(attributes, 1, 0, ct.byref(length)))
    try:
        capabilities = SecurityCapabilities(sid, None, 0, 0)
        checked(
            kernel.UpdateProcThreadAttribute(
                attributes,
                0,
                SECURITY_CAPABILITIES_ATTRIBUTE,
                ct.byref(capabilities),
                ct.sizeof(capabilities),
                None,
                None,
            )
        )
        startup = StartupInfoEx()
        startup.info.size = ct.sizeof(startup)
        startup.attributes = ct.cast(attributes, ct.c_void_p)
        child = ProcessInfo()
        system = Path(os.environ["SystemRoot"]) / "System32"

        command = ct.create_unicode_buffer(subprocess.list2cmdline([str(exe), *arguments]))
        environment = (
            ct.create_unicode_buffer(
                "\0".join(f"{key}={value}" for key, value in sorted(env.items())) + "\0\0"
            )
            if env is not None
            else None
        )
        checked(
            kernel.CreateProcessW(
                str(exe),
                command,
                None,
                None,
                False,
                CREATE_SUSPENDED | EXTENDED_STARTUPINFO_PRESENT | CREATE_NO_WINDOW | 0x400,
                environment,
                str(system),
                ct.byref(startup),
                ct.byref(child),
            )
        )
        try:
            check_token(advapi, kernel, child.process, sid)
            with _worker_job(
                SimpleNamespace(sentinel=child.process),
                (12 * 1024**3 if job_name else 256 * 1024**2),
                max_processes=8 if job_name else 1,
                name=job_name,
            ) as job:
                checked(kernel.ResumeThread(child.thread) != 0xFFFFFFFF)
                try:
                    yield child, job
                finally:
                    jobs = api()
                    if active(jobs, job):
                        if not jobs.TerminateJobObject(job, 1) and active(jobs, job):
                            checked(False)
                    deadline = time.monotonic() + 8
                    while active(jobs, job):
                        if time.monotonic() >= deadline:
                            raise RuntimeError("Could not confirm the sandbox job exited.")
                        time.sleep(0.025)
        finally:
            if kernel.WaitForSingleObject(child.process, 0) != 0:
                if not kernel.TerminateProcess(child.process, 1):
                    checked(kernel.WaitForSingleObject(child.process, 1000) == 0)
                if kernel.WaitForSingleObject(child.process, 8000) != 0:
                    raise RuntimeError("Could not confirm the probe process exited.")
            kernel.CloseHandle(child.thread)
            kernel.CloseHandle(child.process)
    finally:
        kernel.DeleteProcThreadAttributeList(attributes)


def launch_probe(sid, kernel, advapi, exe, arguments):
    with suspended_job(sid, kernel, advapi, exe, arguments) as (child, _):
        if kernel.WaitForSingleObject(child.process, 8000) != 0:
            raise RuntimeError("Restricted process did not exit before its deadline.")
        result = wt.DWORD()
        checked(kernel.GetExitCodeProcess(child.process, ct.byref(result)))
        return result.value


def check_default_loopback(sid, kernel, advapi):
    system = Path(os.environ["SystemRoot"]) / "System32"
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(2)
        server.settimeout(1)
        endpoint = server.getsockname()
        with socket.create_connection(endpoint, timeout=1), server.accept()[0]:
            pass
        result = launch_probe(
            sid,
            kernel,
            advapi,
            system / "curl.exe",
            [
                "--noproxy",
                "*",
                "--connect-timeout",
                "1",
                "--max-time",
                "2",
                f"http://127.0.0.1:{endpoint[1]}/",
            ],
        )
        if result not in {7, 28}:
            raise RuntimeError(f"Unexpected loopback probe exit status {result}.")
        try:
            connection, _ = server.accept()
        except TimeoutError:
            return
        with connection:
            raise RuntimeError("Unconfigured sandbox reached the loopback listener.")


def native_apis():
    pointer = ct.c_void_p
    handle = wt.HANDLE
    dword = wt.DWORD
    boolean = wt.BOOL
    string = wt.LPCWSTR
    userenv = library(
        "userenv",
        [
            (
                "CreateAppContainerProfile",
                ct.c_long,
                [string, string, string, pointer, dword, ct.POINTER(pointer)],
            ),
            ("DeleteAppContainerProfile", ct.c_long, [string]),
        ],
    )
    kernel = library(
        "kernel32",
        [
            (
                "InitializeProcThreadAttributeList",
                boolean,
                [pointer, dword, dword, ct.POINTER(ct.c_size_t)],
            ),
            (
                "UpdateProcThreadAttribute",
                boolean,
                [pointer, dword, ct.c_size_t, pointer, ct.c_size_t, pointer, pointer],
            ),
            ("DeleteProcThreadAttributeList", None, [pointer]),
            (
                "CreateProcessW",
                boolean,
                [
                    string,
                    wt.LPWSTR,
                    pointer,
                    pointer,
                    boolean,
                    dword,
                    pointer,
                    string,
                    ct.POINTER(StartupInfoEx),
                    ct.POINTER(ProcessInfo),
                ],
            ),
            ("ResumeThread", dword, [handle]),
            ("WaitForSingleObject", dword, [handle, dword]),
            ("GetExitCodeProcess", boolean, [handle, ct.POINTER(dword)]),
            ("TerminateProcess", boolean, [handle, dword]),
            ("CloseHandle", boolean, [handle]),
        ],
    )
    advapi = library(
        "advapi32",
        [
            ("FreeSid", pointer, [pointer]),
            ("OpenProcessToken", boolean, [handle, dword, ct.POINTER(handle)]),
            ("GetTokenInformation", boolean, [handle, dword, pointer, dword, ct.POINTER(dword)]),
            ("EqualSid", boolean, [pointer, pointer]),
        ],
    )
    return userenv, kernel, advapi


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--installed-ollama", action="store_true")
    options.add_argument("--verify-default-loopback", action="store_true")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("The AppContainer launch check requires Windows.")
    userenv, kernel, advapi = native_apis()
    pointer = ct.c_void_p
    name = "MLWorkspace.Trial." + uuid4().hex
    sid = pointer()
    hresult(
        userenv.CreateAppContainerProfile(
            name, name, "Temporary ML Workspace trial", None, 0, ct.byref(sid)
        )
    )
    try:
        if args.installed_ollama:
            found = shutil.which("ollama")
            if not found:
                raise RuntimeError("Installed Ollama executable could not be resolved.")
            exe, arguments = Path(found).resolve(), ["--version"]
        else:
            exe = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
            arguments = ["/d", "/c", "exit", "0"]
        if args.verify_default_loopback:
            check_default_loopback(sid, kernel, advapi)
            print("The normal client reached loopback. The sandbox client was blocked.")
        else:
            result = launch_probe(sid, kernel, advapi, exe, arguments)
            if result:
                raise RuntimeError(f"Restricted process returned {result}.")
    finally:
        advapi.FreeSid(sid)
        hresult(userenv.DeleteAppContainerProfile(name))
    print("Verified the sandbox SID, zero capabilities, bounded launch, exit and profile removal.")
    print("No network filtering or loopback exemption was applied.")


if __name__ == "__main__":
    main()
