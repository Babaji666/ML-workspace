"""Process-level disposable qualification. No production workspace or launcher."""

import multiprocessing as mp
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest
from admission import encode, initialize, receive, request


def claim(workspace):
    return dict(
        action="claim", operation=str(uuid4()), plan="a" * 64, workspace=workspace, generation=0
    )


def race(path, key, scope, barrier, channel):
    barrier.wait(timeout=15)
    try:
        result = receive(channel, path, key, scope)
        channel.send((os.getpid(), result))
    except ValueError as e:
        channel.send((os.getpid(), str(e)))


@pytest.fixture
def slot():
    with tempfile.TemporaryDirectory(prefix="MLWslot") as directory:
        yield setup_slot(Path(directory))
    assert not Path(directory).exists()


def setup_slot(tmp_path):
    path = tmp_path / "slot.sqlite"
    for scope in ("A", "B"):
        (tmp_path / scope).mkdir()
    key = os.urandom(32)
    initialize(path, key)
    return path, key


def call(slot, msg, worker=None, **changes):
    return request(*slot, encode(slot[1], msg | changes), worker=worker, channel=msg["workspace"])


@pytest.mark.parametrize("iteration", range(3))
def test_race(slot, iteration):
    ctx = mp.get_context("spawn")
    gate = ctx.Barrier(2)
    attempts = []
    for scope in ("A", "B"):
        msg = claim(scope)
        receiver, sender = ctx.Pipe()
        proc = ctx.Process(target=race, args=(*slot, scope, gate, sender))
        proc.start()
        receiver.send_bytes(encode(slot[1], msg))
        attempts.append((msg, proc, receiver))
    winners = []
    for msg, proc, receiver in attempts:
        proc.join(20)
        assert proc.exitcode == 0 and receiver.poll(2)
        pid, response = receiver.recv()
        print(iteration, msg["workspace"], pid, response)
        if response != "busy":
            assert response[1]
            winners.append(msg)
    (winner,) = winners
    assert call(slot, winner)[1] is False
    with pytest.raises(ValueError, match="altered"):
        call(slot, winner, plan="b" * 64)


def crash_writer(path, key, frame):
    request(path, key, frame, channel="A", interrupt=True)


def test_authority_restart(slot):
    msg = claim("A")
    proc = mp.Process(target=crash_writer, args=(*slot, encode(slot[1], msg)))
    proc.start()
    proc.join(15)
    assert proc.exitcode == 71
    assert call(slot, msg)[1]


def worker():
    return subprocess.Popen([sys.executable, "-I", "-S", "-c", "import time;time.sleep(12)"])


def test_recovery(slot):
    a, b = claim("A"), claim("B")
    job, _ = call(slot, a)
    ref = a | dict(generation=job["generation"], action="recover")
    with worker() as p:
        try:
            call(slot, ref, int(p._handle), action="bind")
            for handle in [None, int(p._handle)]:
                with pytest.raises(ValueError, match="uncertain"):
                    call(slot, ref, handle)
            with pytest.raises(ValueError, match="busy"):
                call(slot, b)
        finally:
            p.kill()
            p.wait(3)
        with pytest.raises(ValueError, match="failed"):
            call(slot, ref, int(p._handle), action="publish")
        with subprocess.Popen([sys.executable, "-I", "-S", "-c", "pass"]) as wrong:
            wrong.wait(4)
            with pytest.raises(ValueError, match="uncertain"):
                call(slot, ref, int(wrong._handle))
        assert call(slot, ref, int(p._handle))[0]["status"] == "interrupted"
        assert call(slot, b)[0]["generation"] == 2
        with pytest.raises(ValueError, match="stale"):
            call(slot, ref, int(p._handle), action="publish")


def test_damage(slot):
    path, key = slot
    msg = claim("A")
    call(slot, msg)
    with sqlite3.connect(path) as db:
        db.execute("update slot set state=x'0001'")
    db.close()
    with pytest.raises(ValueError):
        call(slot, msg)
    path.unlink()
    with pytest.raises(sqlite3.OperationalError):
        call(slot, msg)
    assert not path.exists()


def test_frames(slot):
    key = slot[1]
    msg = claim("B")
    before = slot[0].read_bytes()
    for raw in [
        b"",
        b"X" * 4097,
        encode(key, msg | {"plan": "x" * 5000}),
        encode(os.urandom(32), msg),
        encode(key, msg | {"generation": True}),
        encode(key, msg | {"path": "bad"}),
        encode(key, []),
    ]:
        with pytest.raises(ValueError):
            request(*slot, raw, channel="B")
    assert slot[0].read_bytes() == before


def supervisor(path, key, msg, pid):
    from ml_workspace.llm_windows import api

    handle = api().OpenProcess(0x101000, False, pid)
    call((path, key), msg, handle, action="bind")
    os._exit(72)


def test_supervisor_loss(slot):
    msg = claim("A")
    assert call(slot, msg)[1]
    ref = msg | dict(generation=1)
    with worker() as p:
        try:
            proc = mp.Process(target=supervisor, args=(*slot, ref, p.pid))
            proc.start()
            proc.join(15)
            assert proc.exitcode == 72
            with pytest.raises(ValueError, match="busy"):
                call(slot, claim("B"))
        finally:
            p.kill()
            p.wait(3)
        assert call(slot, ref, int(p._handle), action="recover")[1]


def test_publish_once(slot):
    msg = claim("A")
    call(slot, msg)
    with subprocess.Popen(
        [sys.executable, "-I", "-S", "-c", "import sys;sys.stdin.read(1)"], stdin=subprocess.PIPE
    ) as p:
        handle = int(p._handle)
        call(slot, msg, handle, action="bind", generation=1)
        p.stdin.close()
        p.wait(4)
        assert call(slot, msg, handle, action="publish", generation=1)[1]
        with pytest.raises(ValueError, match="stale"):
            call(slot, msg, handle, action="publish", generation=1)


def test_workspace_channel_rejects_cross_scope(slot):
    msg = claim("B")
    with pytest.raises(ValueError, match="scope"):
        request(*slot, encode(slot[1], msg), channel="A")
    assert call(slot, msg)[1]


def test_bounded_pipe(slot):
    for raw in [b"bad", encode(os.urandom(32), claim("A")), b"x" * 4097]:
        reader, writer = mp.Pipe()
        with reader, writer:
            writer.send_bytes(raw)
            with pytest.raises((ValueError, OSError)):
                receive(reader, *slot, "A")
    assert call(slot, claim("B"))[1]


def lost_reply(path, key, msg):
    call((path, key), msg)
    os._exit(73)


def test_lost_reply_preserves_reservation(slot):
    msg = claim("A")
    proc = mp.Process(target=lost_reply, args=(*slot, msg))
    proc.start()
    proc.join(15)
    assert proc.exitcode == 73
    job, new = call(slot, msg)
    assert not new and job["status"] == "reserved"
    with pytest.raises(ValueError, match="busy"):
        call(slot, claim("B"))
    with pytest.raises(ValueError, match="uncertain"):
        call(slot, msg, action="recover", generation=1)


def test_unreadable_then_reopened(slot):
    import _winapi

    a = claim("A")
    call(slot, a)
    # Exclusive handle only on this generated ledger, no ACL changes.
    handle = _winapi.CreateFile(str(slot[0]), 0x80000000, 0, 0, 3, 0, 0)
    try:
        with pytest.raises(sqlite3.OperationalError):
            call(slot, claim("B"))
    finally:
        _winapi.CloseHandle(handle)
    assert not call(slot, a)[1]
    with pytest.raises(ValueError, match="busy"):
        call(slot, claim("B"))


def test_signed_historical_ledger_cannot_free_active_slot(slot):
    path, key = slot
    old = path.read_bytes()
    call(slot, claim("A"))
    path.write_bytes(old)
    with pytest.raises(ValueError, match="witness"):
        call(slot, claim("B"))


def test_reopen_without_controller_handle(slot):
    msg = claim("A")
    call(slot, msg)
    ref = msg | dict(generation=1)
    with worker() as p:
        try:
            former = mp.Process(target=supervisor, args=(*slot, ref, p.pid))
            former.start()
            former.join(15)
            assert former.exitcode == 72
            with pytest.raises(ValueError, match="uncertain"):
                call(slot, ref, action="recover")
        finally:
            p.kill()
            p.wait(3)
        # The test observer keeps the process object alive, but passes no handle.
        assert call(slot, ref, action="recover")[0]["status"] == "interrupted"


def test_lost_process_object_keeps_capacity_reserved(slot):
    msg = claim("A")
    call(slot, msg)
    ref = msg | dict(generation=1)
    with worker() as p:
        try:
            call(slot, ref, int(p._handle), action="bind")
        finally:
            p.kill()
            p.wait(3)
    p._handle.Close()
    with pytest.raises(ValueError, match="uncertain"):
        call(slot, ref, action="recover")
    with pytest.raises(ValueError, match="busy"):
        call(slot, claim("B"))


def crash_publication(path, key, msg, handle_pid, after_witness):
    from ml_workspace.llm_windows import api

    handle = api().OpenProcess(0x101000, False, handle_pid)
    request(
        path,
        key,
        encode(key, msg),
        channel="A",
        worker=handle,
        interrupt=not after_witness,
        interrupt_after_witness=after_witness,
    )


@pytest.mark.parametrize("after_witness", [False, True])
def test_interrupted_publication(slot, after_witness):
    msg = claim("A")
    call(slot, msg)
    with subprocess.Popen(
        [sys.executable, "-I", "-S", "-c", "import sys;sys.stdin.read(1)"], stdin=subprocess.PIPE
    ) as p:
        call(slot, msg, int(p._handle), action="bind", generation=1)
        p.stdin.close()
        p.wait(4)
        publish = msg | dict(action="publish", generation=1)
        proc = mp.Process(target=crash_publication, args=(*slot, publish, p.pid, after_witness))
        proc.start()
        proc.join(15)
        assert proc.exitcode == (74 if after_witness else 71)
        with pytest.raises(ValueError, match="witness" if after_witness else "busy"):
            call(slot, claim("B"))
        if not after_witness:
            assert call(slot, publish, int(p._handle))[1]


def test_missing_ledger_does_not_reinitialize_over_witness(slot):
    path, key = slot
    call(slot, claim("A"))
    path.unlink()
    with pytest.raises(FileExistsError, match="witness"):
        initialize(path, key)
    assert not path.exists()


def test_reopened_pid_with_wrong_creation_time_keeps_reservation(slot, monkeypatch):
    import admission

    msg = claim("A")
    call(slot, msg)
    ref = msg | dict(generation=1)
    with subprocess.Popen(
        [sys.executable, "-I", "-S", "-c", "import sys;sys.stdin.read(1)"], stdin=subprocess.PIPE
    ) as p:
        call(slot, ref, int(p._handle), action="bind")
        p.stdin.close()
        p.wait(4)
        original = admission.identity

        def mismatched(handle):
            process, created = original(handle)
            return [process, created + 1]

        monkeypatch.setattr(admission, "identity", mismatched)
        with pytest.raises(ValueError, match="uncertain"):
            call(slot, ref, action="recover")
        with pytest.raises(ValueError, match="busy"):
            call(slot, claim("B"))
