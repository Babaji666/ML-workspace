"""Offline readiness and fail-closed release gates."""

import threading

import pytest

from ml_workspace.llm_offline import OfflineGuard, Snapshot


def offline():
    return Snapshot(False, (), ())


def test_only_latest_explicit_readiness_token_is_valid():
    guard = OfflineGuard(offline)
    earlier = guard.arm()
    latest = guard.arm()
    with pytest.raises(RuntimeError):
        guard.check(earlier)
    guard.check(latest)


def test_reconnection_revokes_readiness_and_never_resumes():
    state = [offline()]
    guard = OfflineGuard(lambda: state[0])
    token = guard.arm()
    state[0] = Snapshot(True, (), ())
    with pytest.raises(RuntimeError):
        guard.check(token)
    state[0] = offline()
    with pytest.raises(RuntimeError):
        guard.check(token)


def test_bounded_probe_rejects_timeout_without_waiting_for_worker():
    release = threading.Event()
    guard = OfflineGuard(lambda: (release.wait(4), offline())[1], timeout=0.02)
    try:
        with pytest.raises(RuntimeError, match="inconclusive"):
            guard.arm()
        with pytest.raises(RuntimeError, match="inconclusive"):
            guard.arm()
    finally:
        release.set()


@pytest.mark.parametrize("failure", ["reconnection", "monitor_error", "termination_unconfirmed"])
def test_offline_api_admission_stream_and_recovery(tmp_path, monkeypatch, failure):
    import time
    from contextlib import contextmanager

    from fastapi.testclient import TestClient

    from ml_workspace import llm_lab
    from ml_workspace.api import create_app
    from ml_workspace.storage import Workspace

    changed = threading.Event()
    started = threading.Event()
    stopped = threading.Event()
    confirmed = threading.Event()

    def network():
        if changed.is_set():
            if failure == "monitor_error":
                raise OSError("Fixture cannot read network state.")
            return Snapshot(True, (), ())
        return offline()

    class Runtime:
        available = False
        offline_enabled = True

        def discover(self):
            return [{"name": "fixture:1", "digest": "a" * 64, "qualified": True}]

        def exited(self, _operation):
            return confirmed.is_set()

        def stop(self, _operation):
            if failure != "termination_unconfirmed":
                confirmed.set()
            stopped.set()

        @contextmanager
        def open(self, _operation, _config, _cancelled, *, offline, verify_launch):
            assert offline
            verify_launch()
            yield self

        def identity(self):
            return {"digest": "a" * 64, "version": "fixture"}

        def generate(self, _system, _prompt, emit):
            emit("partial")
            started.set()
            assert stopped.wait(3)
            return {}, {}

    monkeypatch.setattr(llm_lab, "Ollama", Runtime)
    monkeypatch.setattr(llm_lab, "windows_snapshot", network)
    ws = Workspace.initialize(tmp_path / "offline")
    app = create_app(ws.root, local_port=8011)
    base = "/api/v1/lab"
    payload = {"model": "fixture:1", "digest": "a" * 64, "prompt": "synthetic"}
    with TestClient(app, base_url="http://localhost:8011") as api:
        assert api.get(base + "/models").json()["offline_verification_required"]
        assert api.post(base + "/experiments", json=payload).status_code == 409
        old = api.post(base + "/offline/verify").json()["token"]
        header = {"X-MLW-Offline": api.post(base + "/offline/verify").json()["token"]}
        assert (
            api.post(
                base + "/experiments", json=payload, headers={"X-MLW-Offline": old}
            ).status_code
            == 409
        )
        result = api.post(base + "/experiments", json=payload, headers=header)
        assert result.status_code == 202, result.text
        assert started.wait(2)
        assert api.post(base + "/offline/verify").status_code == 409
        assert api.post(base + "/experiments", json=payload, headers=header).status_code == 409
        changed.set()
        assert stopped.wait(2)
        identity = result.json()["id"]
        expected = (
            "termination_unconfirmed"
            if failure == "termination_unconfirmed"
            else "network_interrupted"
        )
        for _ in range(100):
            status = api.get(base + "/experiments/" + identity).json()
            if status.get("evidence", status)["state"] == expected:
                break
            time.sleep(0.02)
        assert status.get("evidence", status)["state"] == expected
        if failure != "termination_unconfirmed":
            assert status["evidence"]["cases"][0]["output"] == "partial"
        changed.clear()
        assert api.post(base + "/experiments", json=payload, headers=header).status_code == 409
        assert len(api.get(base + "/experiments").json()["items"]) == 1
    if failure == "termination_unconfirmed":
        with TestClient(
            create_app(ws.root, local_port=8011), base_url="http://localhost:8011"
        ) as api:
            assert api.post(base + "/offline/verify").status_code == 409
        confirmed.set()
        with TestClient(
            create_app(ws.root, local_port=8011), base_url="http://localhost:8011"
        ) as api:
            assert api.post(base + "/offline/verify").status_code == 200
            status = api.get(base + "/experiments/" + identity).json()
            assert status["evidence"]["state"] == "interrupted"


def test_reusable_worker_and_late_reply():
    workers = []
    block = threading.Event()

    def probe():
        workers.append(threading.current_thread())
        if len(workers) == 2:
            block.wait(2)
        return offline()

    guard = OfflineGuard(probe, timeout=0.1)
    token = guard.arm()
    with pytest.raises(RuntimeError):
        guard.check(token)
    block.set()
    with pytest.raises(RuntimeError):
        guard.check(token)
    assert len(set(workers)) == 1
    guard.close()


def test_adapter_growth_and_reuse():
    from ml_workspace.llm_offline import adapter_buffer

    calls = []

    def enumerate_addresses(_, flags, reserved, buffer, size):
        calls.append(len(buffer))
        if len(buffer) < 80000:
            size._obj.value = 80000
            return 111
        return 0

    first = adapter_buffer(enumerate_addresses, 65536)
    adapter_buffer(enumerate_addresses, len(first))
    assert calls == [65536, 80000, 80000]
