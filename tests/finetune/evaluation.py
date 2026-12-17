"""Synthetic supervised loss and paired evaluation receipts."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .contracts import Count, Digest, Identity, Name, verify_dataset

Nonnegative = Annotated[float, Field(ge=0)]
Reason = Literal["not-scheduled", "not-supported", "not-observed"]


class Observation(Identity):
    value: Nonnegative | None = None
    unavailable: Reason | None = None

    @model_validator(mode="after")
    def atomic_observation(self):
        if (self.value is None) == (self.unavailable is None):
            raise ValueError("Record a value or an unavailable reason")
        return self


class Loss(Identity):
    token_count: Count
    nll_sum: Nonnegative


class Step(Identity):
    step: Count
    elapsed_seconds: Nonnegative
    training: Loss
    validation: Loss | None
    validation_unavailable: Reason | None
    peak_commit_bytes: Observation
    device_utilization_percent: Observation

    @model_validator(mode="after")
    def complete_measurement(self):
        if (self.validation is None) == (self.validation_unavailable is None):
            raise ValueError("Record validation loss or an unavailable reason")
        value = self.device_utilization_percent.value
        if value is not None and value > 100:
            raise ValueError("Utilization exceeds 100 percent")
        memory = self.peak_commit_bytes.value
        if memory is not None and (not memory.is_integer() or memory > 2**53 - 1):
            raise ValueError("Commit must be an exact byte count")
        return self


def verify_history(steps, *, step_limit):
    if not 0 < len(steps) <= step_limit:
        raise ValueError("Missing or excessive step observations")
    previous = -1.0
    for expected, step in enumerate(steps, 1):
        if step.step != expected or step.elapsed_seconds < previous:
            raise ValueError("Step or elapsed time is inconsistent")
        previous = step.elapsed_seconds


class TargetReceipt(Identity):
    example: str
    target: Digest
    token_count: Count


class PairedCase(Identity):
    target: TargetReceipt
    loss: Loss


class EvaluationV1(Identity):
    plan: Digest
    adapter: Digest
    protocol: Name
    held_out: Annotated[tuple[TargetReceipt, ...], Field(min_length=1, max_length=1000)]

    @model_validator(mode="after")
    def unique_examples(self):
        if len({case.example for case in self.held_out}) != len(self.held_out):
            raise ValueError("Duplicate held-out example")
        return self


def paired_delta(frozen, plan, verified_adapter, raw, baseline, candidate):
    if (frozen.plan, frozen.adapter) != (plan.fingerprint, verified_adapter):
        raise ValueError("Evaluation is bound to another plan or adapter")
    split = verify_dataset(plan.dataset, raw)
    membership = split["membership"]
    expected = tuple(case.example for case in frozen.held_out)
    if set(expected) != set(membership["test"]) or set(expected) & (
        set(membership["train"]) | set(membership["validation"])
    ):
        raise ValueError("Evaluation is incomplete or overlaps development partitions")
    if len(baseline) != len(expected) or len(candidate) != len(expected):
        raise ValueError("Missing paired observations")
    total_tokens = 0
    differences = []
    for target, base, tuned in zip(frozen.held_out, baseline, candidate, strict=True):
        if (
            base.target != target
            or tuned.target != target
            or base.loss.token_count != target.token_count
            or tuned.loss.token_count != target.token_count
        ):
            raise ValueError("Unmatched target or token accounting")
        total_tokens += target.token_count
        differences.append(tuned.loss.nll_sum - base.loss.nll_sum)
    # Divide before summing to bound aggregates even for adversarial finite inputs.
    return sum(value / total_tokens for value in differences)
