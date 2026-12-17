"""Local-only synthetic LPAC witnesses. Run from the repository root."""

import ctypes as c
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import uuid
import winreg
from contextlib import ExitStack
from pathlib import Path

from ml_workspace.llm_windows import api

cache = Path(".cache/lpac").resolve()
kernel = api()
userenv = c.WinDLL("userenv")
adv = c.WinDLL("advapi32")
root = Path(os.environ["SystemRoot"])
packet = bytes.fromhex("123401000001000000000000") + b"\x03mlw\x07invalid\0\0\1\0\1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gone(pid):
    handle = kernel.OpenProcess(0x100000, False, int(pid))
    if not handle:
        return c.get_last_error() == 87
    try:
        return kernel.WaitForSingleObject(c.c_void_p(handle), 2000) == 0
    finally:
        kernel.CloseHandle(handle)


def collect(sock):
    try:
        if sock.type == socket.SOCK_STREAM:
            conn, _ = sock.accept()
            with conn:
                conn.settimeout(0.5)
                data = b""
                while len(data) < len(packet) + 2:
                    chunk = conn.recv(64)
                    if not chunk:
                        break
                    data += chunk
                return data == (len(packet)).to_bytes(2, "big") + packet
        return sock.recv(128) == packet
    except TimeoutError:
        return None


def trial(folder, sid, name, mode, *, follow=False):
    with ExitStack() as stack:
        sockets = []
        for host in ["127.0.0.1", "::1"]:
            for typ in [socket.SOCK_STREAM, socket.SOCK_DGRAM]:
                sock = stack.enter_context(
                    socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, typ)
                )
                sock.bind((host, 0))
                if typ == socket.SOCK_STREAM:
                    sock.listen(1)
                sock.settimeout(0.05 if follow else 0.15)
                sockets.append(sock)
        result = subprocess.run(
            [folder / "probe.exe", sid, name, *[str(s.getsockname()[1]) for s in sockets], mode],
            cwd=folder,
            env={
                "SystemRoot": str(root),
                "WINDIR": str(root),
                **{
                    k: os.environ[k]
                    for k in ("USERPROFILE", "LOCALAPPDATA", "APPDATA", "SystemDrive")
                },
            },
            timeout=17,
            capture_output=True,
            text=True,
        )
        fields = dict(re.findall(r"(\w+)=([\w.]+)", result.stdout))
        exits = {
            k: gone(v)
            for k, v in fields.items()
            if k.startswith("live") or k in ("owned", "child_pid", "extra_pid", "host_pid")
        }
        witnesses = [collect(s) for s in sockets]
        startup = None
        if "entry" in fields:
            startup = round(
                1000 * (int(fields["entry"]) - int(fields["start"])) / int(fields["frequency"]), 3
            )
        print(
            json.dumps(
                dict(
                    startup_ms=startup,
                    mode=mode,
                    control=sid == "control",
                    code=result.returncode,
                    out=result.stdout,
                    err=result.stderr,
                    exits=exits,
                    witness=witnesses,
                )
            ),
            flush=True,
        )
        if (
            result.returncode != (44 if mode == "loss" else 0)
            or not exits
            or not all(exits.values())
        ):
            if (
                follow
                and exits
                and all(exits.values())
                and result.returncode == 2
                and "response error" in result.stderr
            ):
                raise RuntimeError("worker startup")
            raise RuntimeError("Probe or cleanup incomplete")
        if fields["owned"] != fields["pid"] or fields["input"] != "0":
            raise RuntimeError("Inert prerequisite failed")
        if fields["live0"] != fields["owned"]:
            raise RuntimeError("Ownership mismatch")
        excessive = int(fields["peak_bytes"]) > 64 << 20
        if excessive and mode != "aggregate":
            raise RuntimeError("Unexpected job accounting")
        if follow:
            if fields["active"] != "1" or float(fields["stop_ms"]) > 2000:
                raise RuntimeError("Single process or termination failure")
            if mode in ("load", "demand"):
                if fields["threads"] != "8":
                    raise RuntimeError("missing load")
                denom = 16 * float(fields["work_ms"])
                percent = float(fields["cpu_ms"]) * 100 / denom
                process_percent = float(fields["process_cpu_ms"]) * 100 / denom
                if (mode == "load" and max(percent, process_percent) > 27) or (
                    mode == "demand" and min(percent, process_percent) <= 27
                ):
                    raise RuntimeError("CPU gate")
            if mode == "math" and (
                fields["numeric"] != "50005000"
                or fields["private"] != ("0" if sid == "control" else "5")
            ):
                raise RuntimeError("Python mismatch")
            if mode not in ("net", "aggregate"):
                return
            if fields["child"] == "0" or fields["extra"] == "0":
                raise RuntimeError("Unexpected child")
        if mode == "idle":
            return
        if fields["overcommit"] != "1455":
            raise RuntimeError("Unconfirmed memory ceiling")
        if sid != "control" and (
            any(w is not None for w in witnesses)
            or any(
                fields[k] != "5"
                for k in (
                    "file",
                    "file_write",
                    "secret",
                    "event",
                    "host",
                    "registry",
                    "input_write",
                )
            )
        ):
            raise RuntimeError("Forbidden success or unexpected canary result")
        if sid == "control" and (
            not all(witnesses)
            or any(
                fields[k] != "0"
                for k in (
                    "file",
                    "file_write",
                    "secret",
                    "event",
                    *([] if follow else ["host"]),
                    "registry",
                    "input_write",
                )
            )
        ):
            raise RuntimeError("Control failed")
        if excessive:
            raise RuntimeError("Unexpected job accounting")
        if follow and fields["winsock"] != "0":
            raise RuntimeError("Winsock unavailable")


def main(batch=None):
    name = "MLWProbe" + uuid.uuid4().hex
    key = "Software\\" + name
    profile = Path(os.environ["LOCALAPPDATA"]) / "Packages" / name
    pointer = c.c_void_p()
    sid = c.c_wchar_p()
    if profile.exists():
        raise RuntimeError("Collision")
    print(
        json.dumps(
            dict(name=name, build=sys.getwindowsversion().build, binary=digest(cache / "probe.exe"))
        ),
        flush=True,
    )
    hr = userenv.CreateAppContainerProfile(name, name, name, None, 0, c.byref(pointer))
    if hr:
        raise OSError(hex(hr & 0xFFFFFFFF))
    try:
        if not adv.ConvertSidToStringSidW(pointer, c.byref(sid)):
            raise c.WinError()
        print("sid", sid.value, flush=True)
        with tempfile.TemporaryDirectory(prefix=name) as tmp:
            path = Path(tmp)
            for filename in ["probe.exe", "private.exe"]:
                shutil.copyfile(cache / "probe.exe", path / filename)
            for filename in ["input", "private", "secret"]:
                (path / filename).write_bytes(b"X" + os.urandom(32))
            hashes = {p.name: digest(p) for p in path.iterdir()}
            for p in [path, path / "probe.exe", path / "input"]:
                subprocess.run(
                    [root / "System32/icacls.exe", p, "/grant", "*" + sid.value + ":(RX)"],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key):
                pass
            try:
                if batch:
                    batch(path, sid.value, name)
                    return
                trial(path, "control", name, "idle")
                trial(path, "control", name, "loss")
                trial(path, "control", name, "timeout")
                for mode in ("idle", "idle", "idle", "cancel", "timeout", "loss", "cancel"):
                    trial(path, sid.value, name, mode)
                    if hashes != {p.name: digest(p) for p in path.iterdir()}:
                        raise RuntimeError("Staging changed")
                print("hashes stable", hashes, flush=True)
            finally:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    finally:
        hr = userenv.DeleteAppContainerProfile(name)
        if pointer.value:
            adv.FreeSid(pointer)

        print(
            "cleanup",
            hr,
            "profile_exists",
            profile.exists(),
            "scratch_exists",
            path.exists() if "path" in locals() else None,
            flush=True,
        )
        for location in (
            [
                key,
                r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion"
                r"\AppContainer\Mappings" + chr(92) + sid.value,
            ]
            if sid
            else [key]
        ):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, location):
                    raise RuntimeError("Residual registry state")
            except FileNotFoundError:
                pass
        print("registry and mapping absent")
        if hr or profile.exists():
            raise RuntimeError("Profile cleanup incomplete")


if __name__ == "__main__":
    main()
