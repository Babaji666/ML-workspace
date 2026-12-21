"""Switch between verified owner-review wheel installations."""

import argparse
import ctypes
import hashlib
import json
import msvcrt
import os
import re
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import ExitStack, closing
from ctypes import wintypes
from pathlib import Path
from uuid import uuid4

WORKSPACE_FILES = ("workspace.json", "metadata.sqlite3", "blobs")
TOKEN = re.compile(r"[0-9a-f]{32}")
WAIT_SECONDS = 30
SETTINGS = ("OLLAMA_MODELS", "MLW_OFFLINE_LAB", "MLW_OLLAMA_QUALIFICATION")
TRUSTED = "MLW_TRUSTED_OLLAMA"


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
    if not marker.is_file() or marker.resolve() != marker:
        raise ValueError("The listener has no managed launch record.")
    record = json.loads(marker.read_text(encoding="utf-8"))
    if pid is None or record.get("pid") != pid:
        raise ValueError("Managed launch record does not match the loopback listener.")
    if not TOKEN.fullmatch(record.get("token", "")):
        raise ValueError("Invalid managed launch token.")
    if "created" in record and process_creation(pid) != record["created"]:
        raise ValueError("Managed process creation identity changed.")
    return record


def process_creation(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x101000, False, pid)
    if not handle:
        error = ctypes.get_last_error()
        if error == 87:  # ERROR_INVALID_PARAMETER for an absent, validated PID
            return None
        raise OSError(error, "Cannot verify managed process identity")
    process = ctypes.c_void_p(handle)
    try:
        wait = kernel.WaitForSingleObject(process, 0)
        if wait == 0:
            return None
        if wait != 258:
            raise OSError(ctypes.get_last_error(), "Cannot check managed process lifetime")
        created, exited, system, user = (wintypes.FILETIME() for _ in range(4))
        if not kernel.GetProcessTimes(
            process,
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(system),
            ctypes.byref(user),
        ):
            raise OSError(ctypes.get_last_error(), "Cannot read managed process creation time")
        return (created.dwHighDateTime << 32) | created.dwLowDateTime
    finally:
        kernel.CloseHandle(process)


def launch_settings(model_store=None):
    settings = {key: os.environ.get(key) for key in SETTINGS}
    directory = model_store or settings["OLLAMA_MODELS"] or Path.home() / ".ollama" / "models"
    settings["OLLAMA_MODELS"] = str(Path(directory).resolve())
    if settings["MLW_OLLAMA_QUALIFICATION"]:
        settings["MLW_OLLAMA_QUALIFICATION"] = str(
            Path(settings["MLW_OLLAMA_QUALIFICATION"]).resolve()
        )
    return settings


def child_environment(settings):
    if set(settings) - {TRUSTED} != set(SETTINGS) or any(
        value is not None and (not isinstance(value, str) or "\0" in value)
        for value in settings.values()
    ):
        raise ValueError("Invalid recorded launch environment.")
    if not settings["OLLAMA_MODELS"] or not Path(settings["OLLAMA_MODELS"]).is_absolute():
        raise ValueError("The recorded model directory must be absolute.")
    if TRUSTED in settings and (
        settings[TRUSTED] != "1" or any(settings[key] for key in SETTINGS[1:])
    ):
        raise ValueError("Conflicting Laboratory profiles.")
    environment = {
        key: value for key, value in os.environ.items() if key.upper() not in (*SETTINGS, TRUSTED)
    }
    environment.update({key: value for key, value in settings.items() if value is not None})
    return environment


def recover(review, port, slot):
    from ml_workspace.errors import Conflict
    from ml_workspace.workspace_lock import serve_lock

    workspace = existing_workspace(review / "workspace")
    marker = review / "active.json"
    if not marker.is_file() or marker.resolve() != marker:
        raise ValueError("The managed launch record is missing or redirected.")
    original = marker.read_bytes()
    record = json.loads(original)
    pid = record.get("pid")
    if (
        type(pid) is not int
        or not 0 < pid <= 0xFFFFFFFF
        or not TOKEN.fullmatch(record.get("token", ""))
        or record.get("workspace") != str(workspace)
        or record.get("slot") != str(slot)
        or slot.resolve(strict=True) != slot
    ):
        raise ValueError("The stale record does not match the specified workspace and runtime.")
    if process_creation(pid) is not None or listener(port) is not None:
        raise ValueError("A process or listener still exists. Stale recovery refused.")
    expected = slot_identity(slot)
    if record.get("assets") != expected["assets"] or record.get("identity", expected) != expected:
        raise ValueError("The stale record does not match the verified runtime identity.")
    with ExitStack() as guards:
        for name in (".serve.lock", ".studio.lock", ".lab.lock"):
            path = workspace / name
            if path.resolve() != path:
                raise ValueError("A workspace lock is redirected.")
            try:
                guards.enter_context(serve_lock(workspace, name=name))
            except Conflict as error:
                raise ValueError(
                    "The workspace is still locked. Stale recovery refused."
                ) from error
        reserved = guards.enter_context(socket.socket())
        reserved.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        reserved.bind(("127.0.0.1", port))
        snapshot(workspace)
        if process_creation(pid) is not None or listener(port) is not None:
            raise ValueError("Process or port ownership changed during recovery.")
        if marker.resolve() != marker or marker.read_bytes() != original:
            raise ValueError("The managed record changed during recovery.")
        archive = review / ("active.stale-" + uuid4().hex + ".json")
        marker.rename(archive)
        return archive


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(port, path):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(f"http://127.0.0.1:{port}{path}", timeout=3) as response:
        return response.read()


def served_assets(port, assets):
    for name, digest in assets.items():
        endpoint = "/" if name == "index.html" else "/dashboard-assets/" + name
        if hashlib.sha256(request(port, endpoint)).hexdigest() != digest:
            raise ValueError(f"Unexpected served asset: {name}")


def snapshot(workspace):
    database = workspace / "metadata.sqlite3"
    checks = {}
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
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


def start(slot, review, port, settings=None):
    expected = slot_identity(slot)
    settings = launch_settings() if settings is None else settings
    environment = child_environment(settings)
    token = uuid4().hex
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
        "--launch-token",
        token,
    ]
    with (review / "wheel-server.log").open("ab") as output:
        process = subprocess.Popen(
            command,
            stdout=output,
            stderr=output,
            creationflags=subprocess.CREATE_NO_WINDOW,
            env=environment,
        )
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ValueError("The managed wheel exited before readiness. See wheel-server.log.")
        pid = listener(port)
        if pid is not None and marker.exists():
            record = owned_record(marker, pid)
            if (
                record["token"] != token
                or Path(record.get("slot", "")) != slot
                or record.get("identity") != expected
                or record.get("environment") != settings
            ):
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


def development_identity(slot):
    inventory = slot / "verified-slot.json"
    digest = "a1064bb7110b9c7ed2a63695a2edb9d4ffaf926ff79bc9cc5a1627a5e70d00a5"
    if slot.resolve() != slot or hashlib.sha256(inventory.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected development runtime inventory.")
    return slot_identity(slot)


def open_development(review, port):
    slot = review.parent / "lab-bc76f2e" / "runtime"
    expected = development_identity(slot)
    settings = launch_settings(Path.home() / ".ollama" / "models")
    settings.update(MLW_OFFLINE_LAB=None, MLW_OLLAMA_QUALIFICATION=None)
    settings[TRUSTED] = "1"
    if listener(port) is None:
        start(slot, review, port, settings)
    marker = review / "active.json"
    pid = listener(port)
    record = owned_record(marker, pid)
    if (
        not record.get("created")
        or record.get("slot") != str(slot)
        or record.get("workspace") != str(review / "workspace")
        or record.get("identity") != expected
        or record.get("environment") != settings
    ):
        raise ValueError("Unexpected dashboard, workspace or runtime settings.")
    if json.loads(request(port, "/api/v1/health"))["status"] != "ok":
        raise ValueError("Dashboard unhealthy.")
    if json.loads(request(port, "/api/v1/build")) != expected["build"] | {"workspace_schema": 5}:
        raise ValueError("Live development build mismatch.")
    served_assets(port, expected["assets"])
    if owned_record(marker, listener(port)) != record:
        raise ValueError("Dashboard changed during verification.")
    return pid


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


def serve(review, port, token):
    import uvicorn

    from ml_workspace.api import create_app
    from ml_workspace.storage import Workspace
    from ml_workspace.workspace_lock import serve_lock

    workspace = existing_workspace(review / "workspace")
    slot = Path(sys.prefix).resolve()
    expected = slot_identity(slot)
    marker = review / "active.json"
    if not TOKEN.fullmatch(token or ""):
        raise ValueError("Use the managed Start or Refresh operation.")
    stop_file = review / ("stop-" + token)
    finished = threading.Event()

    def watch():
        while not finished.wait(0.25):
            if stop_file.exists():
                server.should_exit = True
                return

    settings = launch_settings()
    if os.getenv(TRUSTED) == "1":
        settings[TRUSTED] = "1"
    record = json.dumps(
        {
            "pid": os.getpid(),
            "created": process_creation(os.getpid()),
            "token": token,
            "slot": str(slot),
            "workspace": str(workspace),
            "assets": expected["assets"],
            "identity": expected,
            "environment": settings,
        }
    ).encode("utf-8")
    pending = review / ("launch-" + token + ".tmp")
    with pending.open("xb") as handle:
        handle.write(record)
    try:
        os.link(pending, marker)
    finally:
        pending.unlink()
    try:
        host = "127.0.0.1"
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind((host, port))
            port = sock.getsockname()[1]
            with serve_lock(Workspace.open(workspace).root):
                # CPython 3.12 Proactor can skip transport detach on WinError 10054.
                config = uvicorn.Config(
                    create_app(workspace, local_port=port),
                    host=host,
                    port=port,
                    proxy_headers=False,
                    loop="asyncio:SelectorEventLoop",
                )
                server = uvicorn.Server(config)
                threading.Thread(target=watch, daemon=True).start()
                server.run(sockets=[sock])
                if not server.started:
                    raise RuntimeError("Managed server failed to start.")
    finally:
        finished.set()
        stop_file.unlink(missing_ok=True)
        if marker.resolve() == marker and marker.is_file() and marker.read_bytes() == record:
            marker.unlink()


def refresh(review, port, candidate, fallback, settings=None):
    workspace = existing_workspace(review / "workspace")
    preferred = slot_identity(candidate)
    previous_identity = slot_identity(fallback)
    if "build" not in preferred:
        raise ValueError("The candidate wheel has no verified build provenance.")
    current = owned_record(review / "active.json", listener(port))
    previous_settings = current.get("environment")
    if previous_settings is None:
        raise ValueError(
            "The running record has no rollback environment. Use an approved stop/start."
        )
    child_environment(previous_settings)
    if current.get("identity") != previous_identity:
        raise ValueError("The rollback wheel does not match the recorded runtime identity.")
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
        start(candidate, review, port, settings)
        request(port, "/api/v1/storage/check")
        if snapshot(workspace) != before:
            raise ValueError("Workspace identities changed during activation.")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        if listener(port) is not None:
            record = owned_record(review / "active.json", listener(port))
            if Path(record.get("slot", "")) != candidate:
                raise ValueError("The listener is not the managed candidate.") from error
            stop(review, port)
        elif (review / "active.json").exists():
            recover(review, port, candidate)
        start(fallback, review, port, previous_settings)
        request(port, "/api/v1/storage/check")
        if snapshot(workspace) != before:
            raise ValueError("Rollback altered the workspace identities.") from error
        raise ValueError("Candidate failed. Verified the previous wheel after rollback.") from error


def main():
    from ml_workspace.workspace_lock import serve_lock

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=("probe", "serve", "start", "stop", "refresh", "inspect", "recover", "open"),
    )
    parser.add_argument("review", nargs="?", type=Path)
    parser.add_argument("port", nargs="?", type=int)
    parser.add_argument("slots", nargs="*", type=Path)
    parser.add_argument("--models", type=Path)
    parser.add_argument("--launch-token")
    args = parser.parse_args()
    if args.action == "probe":
        print(json.dumps(probe()))
        return
    slot_count = {"start": 1, "refresh": 2, "recover": 1}.get(args.action, 0)
    if (
        args.review is None
        or args.port is None
        or not 1 <= args.port <= 65535
        or len(args.slots) != slot_count
        or (args.models is not None and args.action not in ("start", "refresh"))
    ):
        parser.error("Specify the review path, valid port and the runtime slots for this action.")
    review = args.review.absolute()
    if review.resolve() != review:
        raise ValueError("The review directory is redirected.")
    existing_workspace(review / "workspace")
    slots = [slot.resolve(strict=True) for slot in args.slots]
    if args.action == "serve":
        serve(review, args.port, args.launch_token)
    elif args.action == "inspect":
        print(json.dumps(snapshot(review / "workspace"), indent=2))
    else:
        if (review / ".switch.lock").resolve() != review / ".switch.lock":
            raise ValueError("The launcher lock is redirected.")
        with serve_lock(review, name=".switch.lock"):
            if args.action == "open":
                print(open_development(review, args.port))
            elif args.action == "recover":
                print(recover(review, args.port, slots[0]))
            elif args.action == "start":
                start(slots[0], review, args.port, launch_settings(args.models))
            elif args.action == "stop":
                stop(review, args.port)
            else:
                refresh(review, args.port, *slots, launch_settings(args.models))


if __name__ == "__main__":
    main()
