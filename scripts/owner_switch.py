"""Switch between verified owner-review wheel installations."""

import argparse
import ctypes
import hashlib
import json
import msvcrt
import os
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

WORKSPACE_FILES = ("workspace.json", "metadata.sqlite3", "blobs")
TOKEN = re.compile(r"[0-9a-f]{32}")
WAIT_SECONDS = 30


def existing_workspace(path):
    if (
        not path.is_dir()
        or path.resolve() != path.absolute()
        or any(
            not (path / name).exists() or (path / name).resolve() != path / name
            for name in WORKSPACE_FILES
        )
    ):
        raise ValueError("The expected existing workspace is missing or redirected.")
    if not (path / "metadata.sqlite3").is_file() or not (path / "blobs").is_dir():
        raise ValueError("The expected existing workspace is invalid.")
    return path


def listener(port):
    output = subprocess.check_output(["netstat", "-ano", "-p", "tcp"], text=True)
    address = f"127.0.0.1:{port}"
    rows = [line.split() for line in output.splitlines() if line.strip().startswith("TCP")]
    matches = [
        row for row in rows if row[1].rsplit(":", 1)[-1] == str(port) and row[2].endswith(":0")
    ]
    if not matches:
        return None
    if len(matches) != 1 or matches[0][1] != address:
        raise ValueError("Unexpected listener binding on the selected port.")
    return int(matches[0][-1])


def owned_record(marker, pid):
    if not marker.is_file():
        raise ValueError("The listener has no managed launch record.")
    record = json.loads(marker.read_text(encoding="utf-8"))
    if pid is None or record.get("pid") != pid:
        raise ValueError("Managed launch record does not match the loopback listener.")
    if not TOKEN.fullmatch(record.get("token", "")):
        raise ValueError("Invalid managed launch token.")
    return record


def request(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=3) as response:
        return response.read()


def served_assets(port, assets):
    for name, digest in assets.items():
        endpoint = "/" if name == "index.html" else "/dashboard-assets/" + name
        if hashlib.sha256(request(port, endpoint)).hexdigest() != digest:
            raise ValueError(f"Unexpected served asset: {name}")


def snapshot(workspace):
    database = workspace / "metadata.sqlite3"
    checks = {}
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as connection:
        connection.execute("BEGIN")
        if connection.execute("PRAGMA user_version").fetchone() != (5,):
            raise ValueError("Unexpected workspace database schema.")
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Database integrity check failed.")
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Workspace contains invalid database references.")
        for table in ("datasets", "dataset_versions", "runs", "artifacts"):
            rows = connection.execute(f"SELECT * FROM {table}").fetchall()
            checks[table] = hashlib.sha256(
                json.dumps(sorted(rows, key=repr), default=str).encode()
            ).hexdigest()
    return checks


def slot_identity(slot):
    python = slot / "Scripts" / "python.exe"
    result = subprocess.check_output(
        [str(python), "-IB", str(Path(__file__).resolve()), "probe"], text=True
    )
    identity = json.loads(result)
    if not Path(identity.pop("source")).is_relative_to(slot):
        raise ValueError("The wheel interpreter imports an unexpected package.")
    expected = json.loads((slot / "verified-slot.json").read_text(encoding="utf-8"))
    if identity != expected:
        raise ValueError("The installed wheel differs from the verified runtime inventory.")
    return identity


def probe():
    from importlib.metadata import version

    import ml_workspace

    package = Path(ml_workspace.__file__).resolve().parent

    def hashes(directory, suffixes=None):
        return {
            path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(directory.rglob("*"))
            if path.is_file() and (suffixes is None or path.suffix in suffixes)
        }

    metadata = {
        "version": version("ml-workspace-local"),
        "source": str(package),
        "assets": hashes(package / "static"),
        "backend": hashes(package, {".py", ".sql"}),
    }
    manifest = package / "build-manifest.json"
    if manifest.is_file():
        from ml_workspace.build_identity import verify_build

        build = verify_build(package, metadata["version"])
        if build["verification"] != "matched":
            raise ValueError("Installed manifest does not match the wheel runtime.")
        metadata["build"] = build
    return metadata


def start(slot, review, port):
    expected = slot_identity(slot)
    marker = review / "active.json"
    if listener(port) is not None or marker.exists():
        raise ValueError("Cannot start while a listener or managed record exists.")
    command = [
        str(slot / "Scripts" / "python.exe"),
        "-IB",
        str(Path(__file__).resolve()),
        "serve",
        str(review),
        str(port),
    ]
    with (review / "wheel-server.log").open("ab") as output:
        process = subprocess.Popen(
            command, stdout=output, stderr=output, creationflags=subprocess.CREATE_NO_WINDOW
        )
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ValueError("The managed wheel exited before readiness. See wheel-server.log.")
        pid = listener(port)
        if pid is not None and marker.exists():
            record = owned_record(marker, pid)
            if Path(record.get("slot", "")) != slot or record.get("assets") != expected["assets"]:
                raise ValueError("Managed wheel does not match the requested runtime.")
            try:
                if json.loads(request(port, "/api/v1/health"))["status"] != "ok":
                    raise ValueError("The owner API is unhealthy.")
                served_assets(port, expected["assets"])
                if "build" in expected:
                    actual = json.loads(request(port, "/api/v1/build"))
                    if actual != expected["build"] | {"workspace_schema": 5}:
                        raise ValueError("Unexpected live build identity.")
                return
            except (TimeoutError, urllib.error.URLError):
                pass
        time.sleep(0.25)
    raise ValueError("Timed out waiting for the managed wheel.")


def stop(review, port):
    marker = review / "active.json"
    pid = listener(port)
    record = owned_record(marker, pid)
    if Path(record.get("workspace", "")) != review / "workspace":
        raise ValueError("The managed listener uses another workspace.")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if not handle:
        raise OSError(ctypes.get_last_error(), "Cannot observe the managed process exit")
    try:
        signal_stop(review, port, record, kernel, ctypes.c_void_p(handle))
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def signal_stop(review, port, record, kernel, process_handle):
    marker = review / "active.json"
    if owned_record(marker, listener(port)) != record:
        raise ValueError("Managed process changed during stop preflight.")
    with (review / ("stop-" + record["token"])).open("x"):
        pass
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if (
            kernel.WaitForSingleObject(process_handle, 0) == 0
            and not marker.exists()
            and listener(port) is None
        ):
            lock = review / "workspace" / ".serve.lock"
            with lock.open("r+b") as handle:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            return
        time.sleep(0.25)
    raise ValueError("The managed listener did not shut down cleanly.")


def serve(review, port):
    from uuid import uuid4

    from ml_workspace.cli import main

    workspace = existing_workspace(review / "workspace")
    slot = Path(sys.prefix).resolve()
    expected = slot_identity(slot)
    marker = review / "active.json"
    token = uuid4().hex
    stop_file = review / ("stop-" + token)
    finished = threading.Event()

    def watch():
        while not finished.wait(0.25):
            if stop_file.exists():
                signal.raise_signal(signal.SIGINT)
                return

    with marker.open("x", encoding="utf-8") as handle:
        json.dump(
            {
                "pid": os.getpid(),
                "token": token,
                "slot": str(slot),
                "workspace": str(workspace),
                "assets": expected["assets"],
            },
            handle,
        )
    try:
        threading.Thread(target=watch, daemon=True).start()
        sys.argv = ["mlw", "serve", "--workspace", str(workspace), "--port", str(port)]
        main()
    finally:
        finished.set()
        stop_file.unlink(missing_ok=True)
        marker.unlink()


def refresh(review, port, candidate, fallback):
    workspace = existing_workspace(review / "workspace")
    preferred = slot_identity(candidate)
    slot_identity(fallback)
    if "build" not in preferred:
        raise ValueError("The candidate wheel has no verified build provenance.")
    current = owned_record(review / "active.json", listener(port))
    if current["assets"] != slot_identity(fallback)["assets"]:
        raise ValueError("The rollback wheel does not match the current served asset inventory.")
    if current.get("slot"):
        if Path(current["slot"]) != fallback:
            raise ValueError("The fallback runtime is not the running verified wheel.")
    else:
        running = json.loads(
            subprocess.check_output(
                [current["python"], "-IB", str(Path(__file__).resolve()), "probe"],
                text=True,
            )
        )
        if Path(running.pop("source")) != Path(current["package"]):
            raise ValueError("The editable rollback source does not match the running owner.")
        if running != slot_identity(fallback):
            raise ValueError("The fallback wheel differs from the running application.")
    served_assets(port, current["assets"])
    request(port, "/api/v1/storage/check")
    before = snapshot(workspace)
    stop(review, port)
    try:
        start(candidate, review, port)
        request(port, "/api/v1/storage/check")
        if snapshot(workspace) != before:
            raise ValueError("Workspace identities changed during activation.")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        if listener(port) is not None:
            record = owned_record(review / "active.json", listener(port))
            if Path(record.get("slot", "")) != candidate:
                raise ValueError("The listener is not the managed candidate.") from error
            stop(review, port)
        start(fallback, review, port)
        request(port, "/api/v1/storage/check")
        if snapshot(workspace) != before:
            raise ValueError("Rollback altered the workspace identities.") from error
        raise ValueError("Candidate failed. Verified the previous wheel after rollback.") from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("probe", "serve", "start", "stop", "refresh", "inspect"))
    parser.add_argument("review", nargs="?", type=Path)
    parser.add_argument("port", nargs="?", type=int)
    parser.add_argument("slots", nargs="*", type=Path)
    args = parser.parse_args()
    if args.action == "probe":
        print(json.dumps(probe()))
        return
    review = args.review.absolute()
    if review.resolve() != review:
        raise ValueError("The review directory is redirected.")
    existing_workspace(review / "workspace")
    slots = [slot.resolve(strict=True) for slot in args.slots]
    if args.action == "serve":
        serve(review, args.port)
    elif args.action == "start":
        start(slots[0], review, args.port)
    elif args.action == "stop":
        stop(review, args.port)
    elif args.action == "inspect":
        print(json.dumps(snapshot(review / "workspace"), indent=2))
    else:
        refresh(review, args.port, *slots)


if __name__ == "__main__":
    main()
