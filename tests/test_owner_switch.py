import importlib.util
import json
import socket
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace
from ml_workspace.workspace_lock import serve_lock

SCRIPT = Path(__file__).parents[1] / "scripts" / "owner_switch.py"


def load_script():
    spec = importlib.util.spec_from_file_location("owner_switch", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_refuses_missing_workspace_without_initializing(tmp_path):
    switch = load_script()
    with pytest.raises(ValueError, match="existing"):
        switch.existing_workspace(tmp_path / "workspace")
    assert list(tmp_path.iterdir()) == []


def test_refuses_configuration_without_database(tmp_path):
    switch = load_script()
    workspace = Workspace.initialize(tmp_path / "workspace")
    with pytest.raises(ValueError, match="existing"):
        switch.existing_workspace(workspace.root)


def test_refuses_unknown_listener_and_stale_marker(tmp_path):
    switch = load_script()
    marker = tmp_path / "active.json"
    marker.write_text('{"pid": 123, "token": "' + "a" * 32 + '"}', encoding="ascii")
    with pytest.raises(ValueError, match="listener"):
        switch.owned_record(marker, 456)
    with pytest.raises(ValueError, match="listener"):
        switch.owned_record(marker, None)
    assert not list(tmp_path.glob("stop-*"))


@pytest.fixture
def stale_launcher(tmp_path, monkeypatch):
    switch = load_script()
    review = tmp_path.resolve()
    workspace = Workspace.initialize(review / "workspace")
    WorkspaceService(workspace).database.migrate()
    slot = review / "runtime"
    slot.mkdir()
    record = {
        "pid": 123,
        "token": "a" * 32,
        "slot": str(slot),
        "workspace": str(workspace.root),
        "assets": {"index.html": "sample"},
    }
    marker = review / "active.json"
    marker.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(switch, "slot_identity", lambda slot: {"assets": record["assets"]})
    monkeypatch.setattr(switch, "process_creation", lambda pid: None, raising=False)
    return switch, review, slot, marker


def test_archives_dead_record_without_changing_workspace(stale_launcher):
    switch, review, slot, marker = stale_launcher
    original = marker.read_bytes()
    before = switch.snapshot(review / "workspace")
    archived = switch.recover(review, 0, slot)
    assert archived.read_bytes() == original
    assert not marker.exists()
    assert switch.snapshot(review / "workspace") == before


def test_workspace_snapshot_closes_sqlite_connection(stale_launcher, monkeypatch):
    switch, review, _, _ = stale_launcher
    connect = switch.sqlite3.connect
    opened = []
    closed = []

    class TrackedConnection(switch.sqlite3.Connection):
        def close(self):
            closed.append(self)
            super().close()

    def tracked_connect(*args, **kwargs):
        connection = connect(*args, **kwargs, factory=TrackedConnection)
        opened.append(connection)
        return connection

    monkeypatch.setattr(switch.sqlite3, "connect", tracked_connect)
    try:
        switch.snapshot(review / "workspace")
        assert len(opened) == 1
        assert closed == opened
    finally:
        for connection in opened:
            connection.close()


@pytest.mark.parametrize("obstacle", ["live", "locked", "listener", "wrong slot"])
def test_stale_recovery_refuses_uncertain_ownership(stale_launcher, monkeypatch, obstacle):
    switch, review, slot, marker = stale_launcher
    original = marker.read_bytes()
    with socket.socket() as listener:
        port = 0
        if obstacle == "live":
            monkeypatch.setattr(switch, "process_creation", lambda pid: 100)
        elif obstacle == "listener":
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
        elif obstacle == "wrong slot":
            slot = review
        lock_name = ".studio.lock" if obstacle == "locked" else "test.lock"
        with serve_lock(review / "workspace", name=lock_name), pytest.raises((ValueError, OSError)):
            switch.recover(review, port, slot)
    assert marker.read_bytes() == original


def test_model_store_is_explicit_and_old_environment_can_be_restored(tmp_path, monkeypatch):
    switch = load_script()
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "inherited"))
    previous = switch.launch_settings()
    explicit = switch.launch_settings(tmp_path / "candidate")
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "changed"))
    assert explicit["OLLAMA_MODELS"] == str((tmp_path / "candidate").resolve())
    assert switch.child_environment(previous)["OLLAMA_MODELS"] == str(
        (tmp_path / "inherited").resolve()
    )


def test_recovery_refuses_a_changed_marker(stale_launcher, monkeypatch):
    switch, review, slot, marker = stale_launcher
    changed = b'{"changed": true}'
    monkeypatch.setattr(switch, "snapshot", lambda workspace: marker.write_bytes(changed))
    with pytest.raises(ValueError, match="changed"):
        switch.recover(review, 0, slot)
    assert marker.read_bytes() == changed
    assert not list(review.glob("active.stale-*.json"))


def test_recovery_refuses_replaced_backend_with_the_same_assets(stale_launcher, monkeypatch):
    switch, review, slot, marker = stale_launcher
    record = json.loads(marker.read_bytes())
    record["identity"] = {"assets": record["assets"], "backend_tree_sha256": "original"}
    marker.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(
        switch,
        "slot_identity",
        lambda slot: {"assets": record["assets"], "backend_tree_sha256": "replacement"},
    )
    with pytest.raises(ValueError, match="runtime identity"):
        switch.recover(review, 0, slot)
    assert json.loads(marker.read_bytes()) == record


def test_launcher_does_not_follow_redirects():
    switch = load_script()
    paths = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            paths.append(self.path)
            self.send_response(302 if self.path == "/check" else 200)
            if self.path == "/check":
                self.send_header("Location", "/foreign")
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            with pytest.raises(urllib.error.HTTPError) as error:
                switch.request(server.server_port, "/check")
            assert error.value.code == 302
            assert paths == ["/check"]
        finally:
            server.shutdown()
            thread.join()


def test_managed_windows_server_avoids_proactor_reset_leak(tmp_path, monkeypatch):
    import asyncio
    import sys

    import uvicorn

    switch = load_script()
    workspace = Workspace.initialize(tmp_path / "workspace")
    WorkspaceService(workspace).database.migrate()
    monkeypatch.setattr(switch, "slot_identity", lambda slot: {"assets": {}})
    monkeypatch.setattr(sys, "argv", ["launcher"])
    observed = []

    def inspect_loop(server, sockets):
        observed.append(server.config.get_loop_factory())
        server.started = True

    monkeypatch.setattr(uvicorn.Server, "run", inspect_loop)
    switch.serve(tmp_path, 0, "f" * 32)
    assert observed == [asyncio.SelectorEventLoop]
    assert not (tmp_path / "active.json").exists()


@pytest.mark.parametrize("field", ["created", "identity", "workspace", "slot", "environment"])
def test_desktop_rejects_unverified_listener_before_http(tmp_path, monkeypatch, field):
    switch = load_script()
    slot = tmp_path / "lab-045c71b" / "runtime"
    slot.mkdir(parents=True)
    (slot / "verified-slot.json").write_bytes(b"fixture")
    monkeypatch.setattr(switch, "development_identity", lambda path: {})
    monkeypatch.setattr(switch, "listener", lambda port: 123)
    monkeypatch.setattr(switch, "request", lambda *args: pytest.fail("unexpected HTTP"))
    review = tmp_path / "review"
    settings = switch.launch_settings(Path.home() / ".ollama" / "models")
    settings.update(MLW_OFFLINE_LAB=None, MLW_OLLAMA_QUALIFICATION=None)
    settings[switch.TRUSTED] = "1"
    record = dict(
        created=123,
        identity={},
        workspace=str(review / "workspace"),
        slot=str(slot),
        environment=settings,
    )
    del record[field]
    monkeypatch.setattr(switch, "owned_record", lambda *args: record)
    with pytest.raises(ValueError, match="Unexpected dashboard"):
        switch.open_development(review, 8010)
