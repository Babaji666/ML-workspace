import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest

from .contracts import (
    AdapterV1,
    BaseModelV1,
    FileIdentity,
    InstructionDatasetV1,
    PlanV1,
    RecipeV1,
    Target,
    Tensor,
    TokenizerV1,
    registry_status,
    verify_adapter,
    verify_dataset,
)
from .evaluation import (
    EvaluationV1,
    Loss,
    Observation,
    PairedCase,
    Step,
    TargetReceipt,
    paired_delta,
    verify_history,
)
from .lifecycle import ReservationLedger, Supervisor, decode_frame
from .planner import preview

VECTORS = Path(__file__).with_name("planner-v1.json")
ZERO = "0" * 64
OTHER = "a" * 64


def file(name, raw=b"synthetic"):
    return FileIdentity(name=name, sha256=sha256(raw).hexdigest(), size=len(raw))


@pytest.fixture
def bundle():
    raw = "\n".join(
        json.dumps({"id": str(i), "instruction": f"synthetic {i}", "response": "fixture"})
        for i in range(30)
    ).encode()
    split = preview(raw, 42)
    plan = PlanV1(
        base=BaseModelV1(
            revision=ZERO,
            architecture="fixture",
            config=file("base.json"),
            shards=(file("base.safetensors"),),
        ),
        tokenizer=TokenizerV1(
            config=file("tokenizer.json"),
            vocabulary=file("vocab.json"),
            template=file("template.json"),
            special_tokens=file("special.json"),
        ),
        dataset=InstructionDatasetV1(
            source=file("fixture.jsonl", raw),
            logical_digest=split["logicalDigest"],
            split_digest=split["membershipDigest"],
            split_receipt=split["receipt"],
            seed=42,
        ),
        recipe=RecipeV1(
            rank=8,
            alpha=16.0,
            dropout=0.0,
            learning_rate=0.01,
            optimizer="adamw",
            steps=2,
            sequence_limit=128,
            seed=42,
        ),
        profile=OTHER,
        targets=tuple(
            Target(
                module=name, base_tensor="base", adapter=adapter, input_width=16, output_width=32
            )
            for name, adapter in (("q", "q"), ("k", "k"), ("alias", "q"))
        ),
    )
    tensors = []
    offset = 0
    for name in ("q", "k"):
        for suffix, shape in (("A", (8, 16)), ("B", (32, 8))):
            end = offset + 4 * shape[0] * shape[1]
            tensors.append(
                Tensor(name=f"{name}.{suffix}", dtype="F32", shape=shape, start=offset, end=end)
            )
            offset = end
    payload = bytes(offset)
    manifest = AdapterV1(
        plan=plan.fingerprint,
        base=plan.base.fingerprint,
        tokenizer=plan.tokenizer.fingerprint,
        file=file("adapter.safetensors", payload),
        step=2,
        tensors=tuple(tensors),
    )
    return raw, split, plan, manifest, payload


def changed(model, **fields):
    return type(model).model_validate({**model.model_dump(), **fields})


def test_python_oracle_matches_frontend_vectors(bundle):
    vectors = json.loads(VECTORS.read_text(encoding="utf-8"))
    for source, expected in zip(vectors["sources"], vectors["expected"], strict=True):
        assert preview(source.encode(), vectors["seed"]) == expected
    assert bundle[2].trainable == vectors["parameters"]["trainable"]
    assert bundle[2].recipe.alpha / bundle[2].recipe.rank == vectors["parameters"]["scaling"]


@pytest.mark.parametrize(
    "raw",
    [
        b"\xff",
        b"\xef\xbb\xbf{}",
        b'{"id":"a","id":"b"}',
        b'{"group":{"a":"b"}}',
        b'{"id":"a","instruction":"a","response":1e999}',
        b'{"id":"a"}',
        b" " * (256 * 1024 + 1),
        b'{"id":"a","instruction":"a","response":"b"}\n' * 1001,
        b'{"id":"a","instruction":"a","response":"b"}\n{"id":"a","instruction":"a","response":"b"}',
        b'{"id":"a","instruction":"a","response":"b"}\n{"id":"c","instruction":"a","response":"c"}',
    ],
)
def test_jsonl_rejects_malformed_or_ambiguous_input(raw):
    with pytest.raises(ValueError):
        preview(raw, 42)


def test_dataset_identity_rejects_substitution(bundle):
    raw, split, plan, _, _ = bundle
    assert verify_dataset(plan.dataset, raw) == split
    with pytest.raises(ValueError, match="identity"):
        verify_dataset(plan.dataset, raw + b"\n")
    with pytest.raises(ValueError, match="receipt"):
        changed(plan.dataset, split_receipt=OTHER)
    with pytest.raises(ValueError, match="identity"):
        verify_dataset(changed(plan.dataset, seed=43), raw)


@pytest.mark.parametrize("name", ["../x", "C:x", "dir/a", "a\\b", "CON.json", "file."])
def test_path_is_flat_and_portable(name):
    with pytest.raises(ValueError):
        file(name)


@pytest.mark.parametrize(
    "fields",
    [
        {"rank": 0},
        {"rank": True},
        {"rank": 1.5},
        {"alpha": float("inf")},
        {"alpha": 5e-324},
        {"dropout": 1.0},
        {"learning_rate": float("nan")},
    ],
)
def test_invalid_recipe(bundle, fields):
    with pytest.raises(ValueError):
        changed(bundle[2].recipe, **fields)


def test_rejects_ambiguous_identity_and_alias(bundle):
    plan = bundle[2]
    with pytest.raises(ValueError, match="Ambiguous"):
        changed(plan.base, shards=(file("BASE.JSON"),))
    with pytest.raises(ValueError, match="alias"):
        changed(plan, targets=(*plan.targets[:2], changed(plan.targets[2], input_width=32)))
    with pytest.raises(ValueError, match="Duplicate"):
        changed(plan, targets=(plan.targets[0], plan.targets[0]))


def test_adapter_registry_distinguishes_missing_incompatible_and_invalid(bundle):
    _, _, plan, manifest, payload = bundle
    assert verify_adapter(manifest, plan, payload) == manifest.fingerprint
    assert plan.fingerprint == "079bcfb70bee77540c0b5af5ecc35670fd39f0336ae7deada9e32ff9c4bbd1f5"
    assert manifest.fingerprint == (
        "9bf33c5c9427e054fbc0f3216dff396b07ad7aea47a7d8266736fd6034f15362"
    )
    assert registry_status(manifest, plan, payload) == "fixture-verified"
    assert registry_status(None, plan, payload) == "missing"
    assert registry_status(changed(manifest, base=OTHER), plan, payload) == "incompatible"
    assert registry_status(manifest, plan, b"\1" + payload[1:]) == "invalid"
    first, *tail = manifest.tensors
    for replacement in (
        changed(first, shape=(16, 8)),
        changed(first, start=1),
        changed(first, name=tail[0].name),
        changed(first, end=first.end + 4),
    ):
        assert (
            registry_status(
                changed(manifest, tensors=(replacement, *tail)),
                plan,
                payload,
            )
            == "invalid"
        )
    assert registry_status(changed(manifest, tensors=tuple(tail)), plan, payload) == "invalid"
    with pytest.raises(ValueError):
        changed(first, dtype="I32")


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b'{"sequence":1,',
        b'{"sequence":1,"sequence":1,"state":"running"}',
        b'{"sequence":true,"state":"running"}',
        b'{"sequence":2,"state":"finished"}',
        b'{"sequence":1,"state":["finished"]}',
        b" " * 4097,
    ],
)
def test_bounded_frames_fail_closed(bad):
    with pytest.raises(ValueError):
        decode_frame(bad, 1)


def test_claim_contention_and_idempotency(bundle):
    plan = bundle[2]
    ledger = ReservationLedger()
    left = Supervisor(ledger, lambda: 0)
    right = Supervisor(ledger, lambda: 0)
    operations = [uuid4(), uuid4()]

    def contend(pair):
        supervisor, operation = pair
        try:
            return supervisor.claim(operation, plan)
        except ValueError as error:
            assert "reserved" in str(error)
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(contend, zip([left, right], operations, strict=True)))
    (job,) = [item for item in results if item is not None]
    assert left.claim(job.operation, plan) == job
    with pytest.raises(ValueError, match="different plan"):
        right.claim(job.operation, changed(plan, profile=ZERO))
    assert decode_frame(b'{"sequence":1,"state":"running"}', 1) == "running"


def test_cancellation_and_recovery_require_confirmed_exit(bundle):
    _, _, plan, manifest, payload = bundle
    ledger = ReservationLedger()
    supervisor = Supervisor(ledger, lambda: 0)
    restarted = Supervisor(ledger, lambda: 1)
    job = supervisor.claim(uuid4(), plan)
    assert supervisor.cancel(job.operation).state == "cancelling"
    with pytest.raises(ValueError, match="cannot publish"):
        supervisor.publish(job.operation, plan, manifest, payload, exit_confirmed=True)
    with pytest.raises(ValueError, match="ownership"):
        restarted.recover(job.operation, owner=uuid4(), exit_confirmed=True)
    assert (
        restarted.recover(job.operation, owner=job.owner, exit_confirmed=False).state
        == "exit-unconfirmed"
    )
    with pytest.raises(ValueError, match="reserved"):
        restarted.claim(uuid4(), plan)
    assert (
        restarted.recover(job.operation, owner=job.owner, exit_confirmed=True).state
        == "interrupted"
    )
    with pytest.raises(ValueError, match="supervisor"):
        supervisor.cancel(job.operation)
    assert restarted.claim(uuid4(), plan).state == "running"


def test_timeout_and_interrupted_publication(bundle):
    _, _, plan, manifest, payload = bundle
    ticks = [0]
    ledger = ReservationLedger()
    supervisor = Supervisor(ledger, lambda: ticks[0])
    job = supervisor.claim(uuid4(), plan)
    with pytest.raises(RuntimeError, match="interruption"):
        supervisor.publish(
            job.operation, plan, manifest, payload, exit_confirmed=True, interrupt=True
        )
    assert supervisor.claim(job.operation, plan).receipt is None
    with pytest.raises(ValueError, match="reserved"):
        supervisor.claim(uuid4(), plan)
    ticks[0] = 120
    assert (
        supervisor.publish(
            job.operation,
            plan,
            manifest,
            payload,
            exit_confirmed=False,
        ).state
        == "timed-out"
    )
    with pytest.raises(ValueError, match="reserved"):
        supervisor.claim(uuid4(), plan)
    assert (
        supervisor.recover(
            job.operation,
            owner=job.owner,
            exit_confirmed=True,
        ).state
        == "timed-out"
    )
    second = supervisor.claim(uuid4(), plan)
    completed = supervisor.publish(second.operation, plan, manifest, payload, exit_confirmed=True)
    assert completed.receipt == manifest.fingerprint
    assert supervisor.cancel(second.operation) == completed


def test_exit_evidence_cannot_be_a_truthy_string(bundle):
    _, _, plan, manifest, payload = bundle
    supervisor = Supervisor(ReservationLedger(), lambda: 0)
    job = supervisor.claim(uuid4(), plan)
    with pytest.raises(ValueError, match="exit evidence"):
        supervisor.publish(job.operation, plan, manifest, payload, exit_confirmed="unknown")
    assert supervisor.claim(job.operation, plan).receipt is None
    with pytest.raises(ValueError, match="exit evidence"):
        supervisor.recover(job.operation, owner=job.owner, exit_confirmed="false")


def test_silent_worker_expiry_does_not_release_the_reservation(bundle):
    plan = bundle[2]
    ticks = [0]
    supervisor = Supervisor(ReservationLedger(), lambda: ticks[0])
    job = supervisor.claim(uuid4(), plan)
    ticks[0] = float("nan")
    with pytest.raises(ValueError, match="Clock evidence"):
        supervisor.expire(job.operation)
    assert supervisor.claim(job.operation, plan) == job
    ticks[0] = 120
    assert supervisor.expire(job.operation).state == "timed-out"
    with pytest.raises(ValueError, match="reserved"):
        supervisor.claim(uuid4(), plan)


def test_cancel_and_publish_have_one_cutover(bundle):
    _, _, plan, manifest, payload = bundle
    ledger = ReservationLedger()
    supervisor = Supervisor(ledger, lambda: 0)
    job = supervisor.claim(uuid4(), plan)

    def publish():
        try:
            return supervisor.publish(job.operation, plan, manifest, payload, exit_confirmed=True)
        except ValueError as error:
            assert "cannot publish" in str(error)
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        publication = pool.submit(publish)
        cancellation = pool.submit(supervisor.cancel, job.operation)
        committed = publication.result()
        observed = cancellation.result()
    if committed is None:
        assert observed.state == "cancelling" and observed.receipt is None
        assert ledger.active == job.operation
    else:
        assert observed == committed and committed.receipt == manifest.fingerprint
        assert ledger.active is None


def test_loss_telemetry_and_monotonic_history():
    missing = Observation(unavailable="not-supported")
    first = Step(
        step=1,
        elapsed_seconds=1.0,
        training=Loss(token_count=4, nll_sum=2.0),
        validation=None,
        validation_unavailable="not-scheduled",
        peak_commit_bytes=Observation(value=2048.0),
        device_utilization_percent=missing,
    )
    second = changed(
        first,
        step=2,
        elapsed_seconds=2.0,
        validation=Loss(token_count=5, nll_sum=2.0),
        validation_unavailable=None,
    )
    verify_history((first, second), step_limit=2)
    for steps in [(), (second,), (first, changed(second, elapsed_seconds=0.0))]:
        with pytest.raises(ValueError):
            verify_history(steps, step_limit=2)
    for invalid in [{}, {"value": 1.0, "unavailable": "not-supported"}, {"value": float("inf")}]:
        with pytest.raises(ValueError):
            Observation(**invalid)
    for loss in [{"token_count": 0, "nll_sum": 0.0}, {"token_count": 1, "nll_sum": float("nan")}]:
        with pytest.raises(ValueError):
            Loss(**loss)
    with pytest.raises(ValueError):
        changed(first, validation_unavailable=None)
    with pytest.raises(ValueError):
        changed(first, device_utilization_percent=Observation(value=101.0))


def test_evaluation_is_paired_complete_and_stays_in_test_partition(bundle):
    raw, split, plan, manifest, payload = bundle
    verified = verify_adapter(manifest, plan, payload)
    targets = tuple(
        TargetReceipt(example=key, target=OTHER, token_count=4)
        for key in split["membership"]["test"]
    )
    assert targets and split["membership"]["train"]
    frozen = EvaluationV1(
        plan=plan.fingerprint, adapter=verified, protocol="fixed-response-mask-v1", held_out=targets
    )
    baseline = [
        PairedCase(target=target, loss=Loss(token_count=4, nll_sum=8.0)) for target in targets
    ]
    tuned = [PairedCase(target=target, loss=Loss(token_count=4, nll_sum=6.0)) for target in targets]
    assert paired_delta(frozen, plan, verified, raw, baseline, tuned) == pytest.approx(-0.5)
    with pytest.raises(ValueError, match="Missing paired"):
        paired_delta(frozen, plan, verified, raw, baseline, tuned[:-1])
    for mismatch in (changed(targets[0], target=ZERO), changed(targets[0], token_count=2)):
        with pytest.raises(ValueError, match="Unmatched"):
            paired_delta(
                frozen,
                plan,
                verified,
                raw,
                baseline,
                [changed(tuned[0], target=mismatch), *tuned[1:]],
            )
    with pytest.raises(ValueError, match="accounting"):
        paired_delta(
            frozen,
            plan,
            verified,
            raw,
            baseline,
            [changed(tuned[0], loss=Loss(token_count=3, nll_sum=6.0)), *tuned[1:]],
        )
    leakage = changed(targets[0], example=split["membership"]["train"][0])
    with pytest.raises(ValueError, match="overlap"):
        paired_delta(
            changed(frozen, held_out=(leakage, *targets[1:])), plan, verified, raw, baseline, tuned
        )


@pytest.mark.parametrize("invalid", [None, "", 0, [], str(uuid4())])
def test_invalid_operation_cannot_claim_slot(bundle, invalid):
    ledger = ReservationLedger()
    first = Supervisor(ledger, lambda: 0)
    second = Supervisor(ledger, lambda: 0)
    with pytest.raises(ValueError, match="operation"):
        first.claim(invalid, bundle[2])
    assert ledger.jobs == {}
    assert second.claim(uuid4(), bundle[2]).state == "running"


def test_timeout_survives_uncertain_recovery_and_release(bundle):
    ledger = ReservationLedger()
    first = Supervisor(ledger, lambda: 0)
    second = Supervisor(ledger, lambda: 120)
    job = first.claim(uuid4(), bundle[2])
    first.clock = lambda: 120
    assert first.expire(job.operation).state == "timed-out"
    second.recover(job.operation, owner=job.owner, exit_confirmed=False)
    with pytest.raises(ValueError, match="reserved"):
        second.claim(uuid4(), bundle[2])
    final = second.recover(job.operation, owner=job.owner, exit_confirmed=True)
    assert final.state == "timed-out"
    assert second.claim(uuid4(), bundle[2]).state == "running"


def test_simultaneous_supervisors_share_one_slot(bundle):
    ledger = ReservationLedger()
    contenders = [Supervisor(ledger, lambda: 0) for _ in range(4)]
    ready = Barrier(len(contenders), timeout=5)

    def compete(supervisor):
        operation = uuid4()
        ready.wait()
        try:
            return supervisor.claim(operation, bundle[2])
        except ValueError as error:
            assert "reserved" in str(error)
            return None

    with ThreadPoolExecutor(max_workers=len(contenders)) as pool:
        (winner,) = [job for job in pool.map(compete, contenders) if job is not None]
    assert ledger.active == winner.operation
    assert ledger.jobs == {winner.operation: winner}
