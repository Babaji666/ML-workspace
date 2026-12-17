"""Disposable single-user admission experiment. Trusted controllers only."""

import ctypes as c
import hashlib
import hmac
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from uuid import UUID

from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.llm_windows import api

MAX_FRAME = 4096
_PROCESS = object()


def encode(key, record):
    body = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    return hmac.digest(key, body, "sha256") + body


def decode(key, raw, limit):
    if (
        type(raw) is not bytes
        or not 32 < len(raw) <= limit
        or not hmac.compare_digest(raw[:32], hmac.digest(key, raw[32:], "sha256"))
    ):
        raise ValueError("invalid envelope")
    text = raw[32:].decode()
    check_depth(text, 5)
    return json.loads(text, object_pairs_hook=unique_fields)


def identity(handle):
    times = [c.c_uint64() for _ in range(4)]
    h = c.c_void_p(handle)
    k = api()
    if not k.GetProcessTimes(h, *map(c.byref, times)):
        raise OSError("unknown process")
    return [k.GetProcessId(h), times[0].value]


def witness_path(path):
    return path.with_suffix(".witness")


def write_witness(path, blob):
    # A separate trusted witness detects ledger-only rollback. The SQLite
    # write lock serializes normal clients. Publish the witness first so a
    # crash between writes blocks the slot instead of restoring old capacity.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as pending:
        temporary = path.parent / os.path.basename(pending.name)
        try:
            pending.write(hashlib.sha256(blob).digest())
            pending.flush()
            os.fsync(pending.fileno())
        except BaseException:
            pending.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, witness_path(path))
    finally:
        temporary.unlink(missing_ok=True)


def verify_witness(path, blob):
    with witness_path(path).open("rb") as source:
        actual = source.read(33)
    if not hmac.compare_digest(actual, hashlib.sha256(blob).digest()):
        raise ValueError("ledger witness mismatch")


@contextmanager
def process_evidence(worker, job, action):
    if worker is not None:
        yield worker
        return
    if action != "recover" or not job.get("instance"):
        raise ValueError("uncertain")
    kernel = api()
    handle = kernel.OpenProcess(0x101000, False, job["instance"][0])
    if not handle:
        raise ValueError("uncertain")
    try:
        yield handle
    finally:
        kernel.CloseHandle(handle)


def initialize(path, key):
    # Called exactly once in a fresh disposable user directory.
    if witness_path(path).exists():
        raise FileExistsError("existing ledger witness")
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("create table slot(id integer primary key check(id=1), state blob not null)")
        blob = encode(key, {"active": None, "jobs": {}})
        db.execute("insert into slot values (1,?)", (blob,))
        write_witness(path, blob)


def container_transition(job, msg, observation):
    """Apply observations supplied by a trusted synthetic controller only."""
    action = msg["action"]
    bound = job.get("container_id")
    if action == "cancel":
        if observation is not None or bound is None:
            raise ValueError("uncertain container ownership")
        if job["status"] == "cancelling":
            return False
        job["status"] = "cancelling"
        return True

    expected = {field: msg[field] for field in ("workspace", "operation", "plan", "generation")}
    if (
        type(observation) is not dict
        or set(observation) != {*expected, "id", "state", "code", "name"}
        or type(observation["generation"]) is not int
        or any(observation[field] != value for field, value in expected.items())
        or observation["name"] != "mlw-" + msg["operation"]
        or type(observation["id"]) is not str
        or not re.fullmatch("[0-9a-f]{64}", observation["id"])
    ):
        raise ValueError("uncertain container ownership")
    full_id = observation["id"]
    if action == "bind":
        if observation["state"] != "running" or observation["code"] is not None:
            raise ValueError("uncertain container creation")
        if bound == full_id and job["status"] == "running":
            return False
        if bound is not None or job["status"] != "reserved":
            raise ValueError("conflicting container identity")
        job.update(container_id=full_id, status="running")
        return True

    code = observation["code"]
    if bound != full_id or observation["state"] != "exited" or type(code) is not int:
        raise ValueError("uncertain container termination")
    if action == "publish" and (job["status"] != "running" or code != 0):
        raise ValueError("container publication refused")
    job["status"] = "published" if action == "publish" else "interrupted"
    return True


def request(
    path,
    key,
    raw,
    *,
    channel,
    worker=None,
    container=_PROCESS,
    interrupt=False,
    interrupt_after_witness=False,
):
    container_request = container is not _PROCESS
    if container_request and worker is not None:
        raise ValueError("mixed execution evidence")
    msg = decode(key, raw, MAX_FRAME)
    if type(msg) is not dict or set(msg) != {
        "action",
        "workspace",
        "operation",
        "plan",
        "generation",
    }:
        raise ValueError("bad fields")
    action, scope, op, plan, gen = (
        msg[k] for k in ("action", "workspace", "operation", "plan", "generation")
    )
    if (
        scope not in ("A", "B")
        or type(op) is not str
        or str(UUID(op)) != op
        or type(plan) is not str
        or not re.fullmatch("[0-9a-f]{64}", plan)
        or type(gen) is not int
        or gen < 0
        or action not in ("claim", "bind", "publish", "recover", "cancel")
    ):
        raise ValueError("invalid request")
    if action == "cancel" and not container_request:
        raise ValueError("invalid action")
    if scope != channel:
        raise ValueError("channel scope mismatch")
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, db:
        db.execute("pragma synchronous=FULL")
        db.execute("begin immediate")
        (data,) = db.execute(
            "select state from slot where id=1 and length(state)<=65536"
        ).fetchone() or (None,)
        state = decode(key, data, 65536)
        verify_witness(path, data)
        jobs = state["jobs"]
        job = jobs.get(op)
        if job and (job["scope"], job["plan"]) != (scope, plan):
            raise ValueError("altered replay")
        if job and job.get("container", False) != container_request:
            raise ValueError("conflicting execution kind")
        if action == "claim":
            if container_request and container is not None:
                raise ValueError("unexpected creation evidence")
            if gen:
                raise ValueError("bad generation")
            if job:
                return job, False
            if state["active"] is not None:
                raise ValueError("busy")
            state["active"] = op
            jobs[op] = job = dict(
                scope=scope, plan=plan, generation=len(jobs) + 1, status="reserved"
            )
            if container_request:
                job["container"] = True
        else:
            if not job or state["active"] != op or job["generation"] != gen:
                raise ValueError("stale")
            if container_request:
                if not container_transition(job, msg, container):
                    return job, False
                if action in ("recover", "publish"):
                    state["active"] = None
            else:
                with process_evidence(worker, job, action) as worker:
                    instance = identity(worker)
                    wait = api().WaitForSingleObject(c.c_void_p(worker), 0)
                    if action == "bind":
                        if job["status"] != "reserved" or wait != 258:
                            raise ValueError("invalid bind")
                        job.update(status="running", instance=instance)
                    else:
                        if job.get("instance") != instance or wait != 0:
                            raise ValueError("uncertain")
                        code = c.c_ulong()
                        if not api().GetExitCodeProcess(c.c_void_p(worker), c.byref(code)):
                            raise ValueError("uncertain")
                        if action == "publish" and code.value:
                            raise ValueError("failed worker")
                        job["status"] = "published" if action == "publish" else "interrupted"
                        state["active"] = None
        blob = encode(key, state)
        if len(blob) > 65536:
            raise ValueError("state capacity")
        db.execute("update slot set state=? where id=1", (blob,))
        if interrupt:
            os._exit(71)
        write_witness(path, blob)
        if interrupt_after_witness:
            os._exit(74)
        return job, True


def receive(connection, path, key, channel):
    """The supervisor assigns the channel before reading any untrusted bytes."""
    return request(path, key, connection.recv_bytes(MAX_FRAME), channel=channel)
