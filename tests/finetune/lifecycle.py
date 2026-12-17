"""In-process reservation and publication contract. Exit is injected evidence."""

import json
import math
import threading
from dataclasses import dataclass, replace
from uuid import UUID, uuid4

from ml_workspace.bounded_json import check_depth, unique_fields

from .contracts import AdapterV1, PlanV1, verify_adapter

MAX_FRAME = 4096


def decode_frame(raw, expected_sequence):
    if not 0 < len(raw) <= MAX_FRAME:
        raise ValueError("Invalid frame size")
    text = raw.decode("utf-8")
    check_depth(text, 1)
    data = json.loads(text, object_pairs_hook=unique_fields)
    if (
        not isinstance(data, dict)
        or set(data) != {"sequence", "state"}
        or type(data["sequence"]) is not int
        or data["sequence"] != expected_sequence
        or data["state"] not in ("running", "checkpoint", "finished")
    ):
        raise ValueError("Invalid frame or sequence")
    return data["state"]


@dataclass(frozen=True)
class Job:
    operation: UUID
    plan: str
    owner: UUID
    deadline: float
    state: str = "running"
    receipt: str | None = None


class ReservationLedger:
    """A shared test double across supervisors. There is no disk persistence."""

    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = {}
        self.active = None


class Supervisor:
    def __init__(self, ledger, clock):
        self.ledger = ledger
        self.clock = clock
        self.owner = uuid4()

    def _now(self):
        now = self.clock()
        if not math.isfinite(now) or now < 0:
            raise ValueError("Clock evidence unavailable")
        return now

    def claim(self, operation, plan: PlanV1):
        with self.ledger.lock:
            if type(operation) is not UUID:
                raise ValueError("Invalid operation identity")
            previous = self.ledger.jobs.get(operation)
            if previous is not None:
                if previous.plan != plan.fingerprint:
                    raise ValueError("Operation already has a different plan")
                return previous
            if self.ledger.active is not None:
                raise ValueError("Resource reserved or worker exit unconfirmed")
            job = Job(operation, plan.fingerprint, self.owner, self._now() + 120)
            self.ledger.jobs[operation] = job
            self.ledger.active = operation
            return job

    def _owned(self, operation):
        job = self.ledger.jobs[operation]
        if job.owner != self.owner:
            raise ValueError("Stale or unrelated supervisor")
        return job

    def _update(self, job, state, receipt=None, *, release=False):
        updated = replace(job, state=state, receipt=receipt)
        self.ledger.jobs[job.operation] = updated
        if release:
            self.ledger.active = None
        return updated

    def cancel(self, operation):
        with self.ledger.lock:
            job = self._owned(operation)
            return self._update(job, "cancelling") if job.state == "running" else job

    def expire(self, operation):
        """Mark a silent worker timed out while preserving its reservation."""
        with self.ledger.lock:
            job = self._owned(operation)
            if job.state in {"running", "cancelling"} and self._now() >= job.deadline:
                return self._update(job, "timed-out")
            return job

    def publish(
        self,
        operation,
        plan: PlanV1,
        manifest: AdapterV1,
        payload,
        *,
        exit_confirmed,
        interrupt=False,
    ):
        if type(exit_confirmed) is not bool:
            raise ValueError("Invalid exit evidence")
        with self.ledger.lock:
            job = self._owned(operation)
            if job.state != "running" or plan.fingerprint != job.plan:
                raise ValueError("Job cannot publish")
            if self._now() >= job.deadline:
                return self._update(job, "timed-out", release=exit_confirmed)
            if not exit_confirmed:
                return self._update(job, "exit-unconfirmed")
            receipt = verify_adapter(manifest, plan, payload)
            if interrupt:
                raise RuntimeError("Injected interruption before publication")
            return self._update(job, "completed", receipt, release=True)

    def recover(self, operation, *, owner, exit_confirmed):
        if type(exit_confirmed) is not bool:
            raise ValueError("Invalid exit evidence")
        with self.ledger.lock:
            job = self.ledger.jobs[operation]
            if job.owner != owner or self.ledger.active != operation:
                raise ValueError("Recovery ownership mismatch")
            if not exit_confirmed:
                if job.state == "timed-out":
                    return job
                return self._update(job, "exit-unconfirmed")
            state = job.state if job.state == "timed-out" else "interrupted"
            return self._update(replace(job, owner=self.owner), state, release=True)
