"""Regression for the disposable Windows qualification server's Studio startup."""

import runpy
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from ml_workspace.storage import Workspace


def test_qualification_server_allows_studio_worker_start(tmp_path):
    if sys.platform != "win32":
        pytest.skip("Studio uses Windows process jobs")
    pytest.importorskip("sklearn")
    script = Path(__file__).resolve().parents[1] / "scripts" / "qualify_lab_candidate.py"
    harness = runpy.run_path(str(script))
    workspace = Workspace.initialize(tmp_path / "workspace")
    with harness["server"](tmp_path, workspace.root, "studio-start") as (client, child):
        rows = "x,target,y\n" + "".join(f"{i},{i % 2},{i % 7}\n" for i in range(60))
        dataset = (
            client.post(
                "/api/v1/dataset-versions",
                data={"name": "Synthetic admission data", "operation_id": uuid4().hex},
                files={"file": ("admission.csv", rows.encode(), "text/csv")},
            )
            .raise_for_status()
            .json()
        )
        operation = uuid4().hex
        client.post(
            "/api/v1/studio/jobs",
            json={
                "operation_id": operation,
                "dataset_version_id": dataset["id"],
                "experiment": "Synthetic admission",
                "recipe": "decision-tree",
                "target": "target",
                "features": ["x", "y"],
                "seed": 42,
                "parameters": {},
            },
        ).raise_for_status()
        last = {}

        def finished():
            last.update(client.get(f"/api/v1/studio/jobs/{operation}").raise_for_status().json())
            return last["phase"] in {"completed", "failed", "cancelled"}

        try:
            harness["wait_for"](finished, 30, "Studio job did not finish within 30 seconds.")
        except RuntimeError as error:
            pytest.fail(f"{error} Last observed status: {last}")
        assert last["phase"] == "completed", last
    assert child.returncode == 0
    assert (tmp_path / "studio-start.stop").is_file()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows qualification server")
def test_qualification_server_forces_cleanup_after_graceful_timeout(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[1] / "scripts" / "qualify_lab_candidate.py"
    harness = runpy.run_path(str(script))
    workspace = Workspace.initialize(tmp_path / "workspace")
    with pytest.raises(RuntimeError, match="needed forced cleanup"):
        with harness["server"](tmp_path, workspace.root, "forced-stop") as (_, child):
            wait = child.wait

            def force_timeout(timeout):
                if timeout == 30:
                    raise subprocess.TimeoutExpired(child.args, timeout)
                return wait(timeout)

            monkeypatch.setattr(child, "wait", force_timeout)
    assert child.returncode is not None


def test_reconnection_retains_timing_evidence_when_generation_completes(tmp_path, monkeypatch):
    from contextlib import contextmanager

    script = Path(__file__).resolve().parents[1] / "scripts" / "qualify_lab_candidate.py"
    qualify = runpy.run_path(str(script))["qualify_reconnection"]
    namespace = qualify.__globals__

    @contextmanager
    def transitions(times):
        yield
        times.append((123, 0))

    monkeypatch.setitem(namespace, "transitions", transitions)
    monkeypatch.setitem(namespace, "reservation", lambda *args, **kwargs: ("/run", "id"))
    monkeypatch.setitem(namespace, "stream", lambda *args: args[-1]())
    monkeypatch.setitem(namespace, "collect", lambda *args: "completed")
    cases = {}
    with pytest.raises(RuntimeError, match="completed"):
        qualify(None, tmp_path, [], cases)
    assert cases["reconnection"]["network_notifications"] == [(123, 0)]
    assert cases["reconnection"]["observed_state"] == "completed"
    assert cases["reconnection"]["verdict"] == "inconclusive"
    assert "reconnect_cue_monotonic_ns" in cases["reconnection"]


def test_reconnection_uses_connected_notification_and_partial_output(tmp_path, monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace

    script = Path(__file__).resolve().parents[1] / "scripts" / "qualify_lab_candidate.py"
    qualify = runpy.run_path(str(script))["qualify_reconnection"]
    namespace = qualify.__globals__
    cases = {}

    @contextmanager
    def transitions(times):
        yield
        cue = cases["reconnection"]["reconnect_cue_monotonic_ns"]
        times.extend([(cue + 10, 0, False), (cue + 100_000_000, 0, True)])

    def reservation(*args, **kwargs):
        assert kwargs["tokens"] == 1024
        assert len(kwargs["extra_cases"]) == 5
        return "/run", "id"

    def collect(client, path, operation, record):
        cue = record["reconnect_cue_monotonic_ns"]
        record["saved"] = {
            "evidence": {
                "offline_interruption": {
                    "detected_monotonic_ns": cue + 150_000_000,
                    "exit_confirmed_monotonic_ns": cue + 250_000_000,
                },
                "cases": [{"state": "partial", "output": "1"}],
            }
        }
        return "network_interrupted"

    monkeypatch.setitem(namespace, "transitions", transitions)
    monkeypatch.setitem(namespace, "reservation", reservation)
    monkeypatch.setitem(namespace, "stream", lambda *args: args[-1]())
    monkeypatch.setitem(namespace, "collect", collect)
    client = SimpleNamespace(post=lambda _: SimpleNamespace(status_code=409))
    qualify(client, tmp_path, [], cases)
    assert cases["reconnection"]["interval_ms"] == {
        "notification_to_detection": 50,
        "exit": 100,
        "notification_to_exit": 150,
    }
    assert cases["reconnection"]["verdict"] == "passed"
