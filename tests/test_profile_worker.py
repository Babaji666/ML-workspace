import hashlib
import io
import json
import os
import sys
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from ml_workspace import profile_worker
from ml_workspace.profile_spill import json_bytes, verify_spill, write_spill
from ml_workspace.profile_worker import (
    JobIdentity,
    ProfileSupervisor,
    ResourceBudget,
    WorkerBusy,
    WorkerDeadlineError,
    WorkerIntegrityError,
    WorkerResourceError,
    pinned_read,
)

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows worker candidate")


def _test_budget():
    policy = ResourceBudget.for_test()
    return replace(
        policy,
        memory_bytes=max(policy.memory_bytes, profile_worker._private_bytes() + 512 * 1024**2),
    )


def identity(path: Path, version: str = "dataset-v1"):
    return JobIdentity(version, hashlib.sha256(path.read_bytes()).hexdigest())


@pytest.fixture
def snapshot(tmp_path):
    path = tmp_path / "source.csv"
    path.write_text("feature,kind\n-0,text\n0.0,\n", encoding="utf-8")
    return path


def test_worker_keeps_transfer_lease_and_matches_existing_output(tmp_path, snapshot):
    from ml_workspace.profile import profile_csv

    with ProfileSupervisor(tmp_path / "scratch", _test_budget()) as supervisor:
        with supervisor.profile(snapshot, identity(snapshot)) as result:
            assert supervisor.active_workers == 0
            assert supervisor.active_transfers == 1
            assert b"".join(result.chunks()) == json_bytes(profile_csv(snapshot))
            assert result.length > 0
        assert supervisor.active_transfers == 0


def test_worker_rejects_wrong_snapshot_digest_and_returns_to_idle(tmp_path, snapshot):
    with ProfileSupervisor(tmp_path / "scratch", _test_budget()) as supervisor:
        with pytest.raises(WorkerIntegrityError):
            supervisor.profile(snapshot, JobIdentity("dataset-v1", "0" * 64))
        assert supervisor.active_workers == supervisor.active_transfers == 0
        with supervisor.profile(snapshot, identity(snapshot)) as result:
            assert json.loads(b"".join(result.chunks()))["rows"] == 2


def test_zero_waiting_slots_rejects_immediately(tmp_path):
    with ProfileSupervisor(tmp_path / "scratch", _test_budget()) as supervisor:
        with supervisor.admit(), supervisor.admit():
            with pytest.raises(WorkerBusy) as failure:
                supervisor.admit()
            assert failure.value.retry_after == 1
        assert supervisor.active_workers == 0


def test_reservation_refusal_does_not_leave_capacity_reserved(tmp_path, snapshot):
    budget = replace(_test_budget(), scratch_bytes=1)
    with ProfileSupervisor(tmp_path / "scratch", budget) as supervisor:
        with pytest.raises(WorkerResourceError):
            supervisor.profile(snapshot, identity(snapshot))
        assert supervisor.active_workers == supervisor.active_transfers == 0
        assert not list(supervisor.session.glob("*.profile"))


def test_pinned_snapshot_cannot_be_replaced(tmp_path, snapshot):
    other = tmp_path / "replacement.csv"
    other.write_text("x\n1\n", encoding="utf-8")
    with pinned_read(snapshot):
        with pytest.raises(PermissionError):
            other.replace(snapshot)
    other.replace(snapshot)
    assert snapshot.read_text(encoding="utf-8") == "x\n1\n"


def test_spill_rejects_corruption_truncation_shape_and_false_summary(snapshot):
    from ml_workspace.profile import profile_csv

    expected = profile_csv(snapshot)
    spill = io.BytesIO()
    length, digest = write_spill(spill, expected, 64 * 1024)
    original = spill.getvalue()
    arguments = {
        "declared_size": length,
        "declared_digest": digest,
        "maximum": 64 * 1024,
        "names": ("feature", "kind"),
    }
    assert verify_spill(spill, **arguments) == len(json_bytes(expected))
    for damaged in (original[:-1], original[:-1] + b"!", original + b"!"):
        with pytest.raises(WorkerIntegrityError):
            verify_spill(io.BytesIO(damaged), **arguments)
    expected["summary"]["missing_cells"] += 1
    forged = io.BytesIO()
    length, digest = write_spill(forged, expected, 64 * 1024)
    with pytest.raises(WorkerIntegrityError, match="reconcile"):
        verify_spill(forged, **(arguments | {"declared_size": length, "declared_digest": digest}))


def stuck_worker(connection, *_):
    with connection:
        time.sleep(60)


def hung_job(connection, _snapshot, _path, binding, _maximum):
    with connection:
        profile_worker._send(connection, {"state": "ready", **binding})
        profile_worker._receive(connection)
        time.sleep(60)


def crashed_worker(*_):
    os._exit(4)


def stale_reply(connection, _snapshot, _path, binding, _maximum):
    with connection:
        profile_worker._send(connection, {"state": "ready", **binding})
        profile_worker._receive(connection)
        binding["generation"] -= 1
        profile_worker._send(
            connection, {"state": "complete", **binding, "length": 1, "payload": ""}
        )


def duplicate_reply(connection, _snapshot, _path, binding, _maximum):
    with connection:
        profile_worker._send(connection, {"state": "ready", **binding})
        profile_worker._receive(connection)
        packet = {"state": "complete", **binding, "length": 1, "payload": ""}
        profile_worker._send(connection, packet)
        profile_worker._send(connection, packet)


@pytest.mark.parametrize(
    ("target", "message"),
    [(stale_reply, "does not match"), (duplicate_reply, "duplicate completion")],
)
def test_bad_worker_identity_is_rejected(monkeypatch, tmp_path, snapshot, target, message):
    monkeypatch.setattr(profile_worker, "_worker", target)
    with ProfileSupervisor(tmp_path / "scratch", _test_budget()) as supervisor:
        with pytest.raises(WorkerIntegrityError, match=message):
            supervisor.profile(snapshot, identity(snapshot))
        assert supervisor.active_workers == supervisor.active_transfers == 0


@pytest.mark.parametrize(
    ("target", "startup", "job", "error"),
    [
        (stuck_worker, 0.2, 1, WorkerDeadlineError),
        (hung_job, 5, 0.15, WorkerDeadlineError),
        (crashed_worker, 5, 1, WorkerIntegrityError),
    ],
)
def test_worker_failure_reaps_child_and_releases_lease(
    monkeypatch, tmp_path, snapshot, target, startup, job, error
):
    original = profile_worker._worker
    monkeypatch.setattr(profile_worker, "_worker", target)
    budget = replace(_test_budget(), startup_s=startup, job_s=job)
    with ProfileSupervisor(tmp_path / "scratch", budget) as supervisor:
        with pytest.raises(error):
            supervisor.profile(snapshot, identity(snapshot))
        assert supervisor.active_workers == supervisor.active_transfers == 0
        assert not list(supervisor.session.glob("*.profile"))
        monkeypatch.setattr(profile_worker, "_worker", original)
        supervisor.budget = _test_budget()
        with supervisor.profile(snapshot, identity(snapshot)) as result:
            assert b'"rows":2' in b"".join(result.chunks())


def test_slow_transfer_has_independent_lease_and_cleanup(tmp_path, snapshot):
    with ProfileSupervisor(tmp_path / "scratch", _test_budget()) as supervisor:
        with supervisor.profile(snapshot, identity(snapshot)) as first:
            reader = first.chunks()
            next(reader)
            assert supervisor.active_workers == 0
            assert supervisor.active_transfers == 1
            with supervisor.profile(snapshot, identity(snapshot)) as second:
                assert supervisor.active_workers == 0
                assert supervisor.active_transfers == 2
                assert b'"rows":2' in b"".join(second.chunks())
            reader.close()
            assert supervisor.active_transfers == 1
        assert supervisor.active_transfers == 0


def test_restart_cleans_only_known_inactive_spill_sessions(tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    orphan = scratch / ("candidate-" + "a" * 32)
    orphan.mkdir()
    (orphan / "lease").write_bytes(b"mlw-profile-spill-v1\n")
    (orphan / ("b" * 32 + ".profile")).write_bytes(b"partial")
    unrelated = scratch / ("candidate-" + "c" * 32)
    unrelated.mkdir()
    (unrelated / "ordinary.txt").write_bytes(b"leave untouched")
    with ProfileSupervisor(scratch, _test_budget()) as first:
        with ProfileSupervisor(scratch, _test_budget()):
            assert not orphan.exists()
            assert unrelated.is_dir()
            assert first.session.is_dir()


def test_elapsed_clock_jump_rejects_even_a_ready_reply(monkeypatch, tmp_path):
    instants = iter((100.0, 100.0, 110.0, 110.0))
    monkeypatch.setattr(profile_worker, "time", SimpleNamespace(monotonic=instants.__next__))
    monkeypatch.setattr(profile_worker, "wait", lambda *_: True)
    monkeypatch.setattr(profile_worker, "_private_bytes", lambda *_: 1)
    monkeypatch.setattr(
        profile_worker, "_receive", lambda *_: pytest.fail("Accepted a late completion")
    )
    with ProfileSupervisor(tmp_path / "scratch", _test_budget()) as supervisor:
        with pytest.raises(WorkerDeadlineError):
            supervisor._wait(object(), SimpleNamespace(is_alive=lambda: True, sentinel=0), 3, 100)
