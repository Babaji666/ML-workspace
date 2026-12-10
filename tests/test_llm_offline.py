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


@pytest.mark.parametrize(
    ("kind", "hardware", "is_filter", "families", "routes", "expected"),
    [
        (71, True, False, (), (), "physical_link"),
        (6, True, False, (), (), "physical_link"),
        (131, False, False, (2,), (), "active_ip_interface"),
        (6, False, False, (23,), (), "active_ip_interface"),
        (6, False, True, (), (), None),
        (6, False, False, (), (), None),
        (6, False, True, (2,), (), "conflicting_evidence"),
        (9999, False, False, (), (), "unknown_interface"),
        (9999, False, False, (2,), (), "active_ip_interface"),
        (6, False, False, (), ((2, 24),), "non_loopback_route"),
        (6, False, False, (), ((23, 64),), "non_loopback_route"),
    ],
)
def test_structural_classification(kind, hardware, is_filter, families, routes, expected):
    from ml_workspace.llm_offline import Interface, classify_network

    links = {1: Interface(1, 24, 1, False, False), 2: Interface(2, kind, 1, hardware, is_filter)}
    adapters = {1: (24, 1, (2, 23), ()), 2: (kind, 1, families, ())}
    ip = {(1, 2): (1, True), (1, 23): (1, True)}
    ip.update({(2, family): (2, True) for family in families})
    assert classify_network(links, ip, adapters, [(2, 2, *row) for row in routes]) == expected


def test_structural_identity_and_binding_change():
    from ml_workspace.llm_offline import Interface, classify_network, consistent_inventory

    links = {1: Interface(1, 24, 1, False, False), 2: Interface(2, 6, 1, False, True)}
    adapters = {1: (24, 1, (2,), ()), 2: (6, 1, (), ())}
    ip = {(1, 2): (1, True)}
    assert (
        classify_network(links, ip | {(2, 23): (42, True)}, adapters, []) == "conflicting_evidence"
    )
    assert classify_network(links, ip, adapters, [(42, 2, 23, 64)]) == "conflicting_evidence"
    with pytest.raises(OSError, match="changed"):
        consistent_inventory((links, ip), (links, ip | {(2, 23): (2, True)}))


def test_measurement_requires_explicit_path_and_verdict():
    from ml_workspace.llm_offline import measurement_matches

    assert measurement_matches("full", "offline-ready", {("full", "offline-ready"): 118})
    assert measurement_matches("early", "rejected", {("early", "rejected"): 119})
    assert not measurement_matches("full", "offline-ready", {("early", "rejected"): 118})
    assert not measurement_matches("full", "offline-ready", {("full", "inconclusive"): 118})
    assert not measurement_matches(
        "full", "offline-ready", {("full", "offline-ready"): 117, ("full", "rejected"): 1}
    )


def test_route_on_disconnected_link_requires_family_evidence():
    from ml_workspace.llm_offline import Interface, classify_network

    links = {1: Interface(1, 24, 1, False, False), 2: Interface(2, 6, 2, True, False)}
    adapters = {1: (24, 1, (2,), ()), 2: (6, 2, (23,), ())}
    ip = {(1, 2): (1, True), (2, 23): (2, False)}
    assert classify_network(links, ip, adapters, [(2, 2, 23, 64)]) is None
    assert classify_network(links, ip, adapters, [(2, 2, 2, 24)]) == "non_loopback_route"


@pytest.mark.skipif(__import__("sys").platform != "win32", reason="Windows counters")
@pytest.mark.parametrize(
    ("sample", "expected", "result"),
    [
        (Snapshot(True, (), (), "early", "default_route"), ("early", "rejected"), 0),
        (Snapshot(False, (), ()), ("full", "offline-ready"), 0),
        (Snapshot(True, (), (), reason="unknown_interface"), ("full", "offline-ready"), 1),
        (Snapshot(True, (), (), "early", "default_route"), ("full", "offline-ready"), 1),
    ],
)
def test_measurement_harness_verdict(sample, expected, result, capsys, monkeypatch):
    import json
    import runpy
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "qualify_lab_candidate.py"
    measure = runpy.run_path(str(script))["measure"]
    # Keep this verdict test independent of CPU accounting.
    measure.__globals__["POLL_SECONDS"] = 0.25
    monkeypatch.setattr(__import__("time"), "process_time", lambda: 0)
    assert measure(*expected, probe=lambda: sample, seconds=0.06) == result
    report = json.loads(capsys.readouterr().out)
    assert report["observations"][0]["verdict"] == sample.verdict
