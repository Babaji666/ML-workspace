"""Evidence-bound scientific findings for the internal C3 fact lane."""

import re
from dataclasses import replace
from typing import Literal

from pydantic import Field

from ml_workspace.comparison import Record, compare_evidence, read_record
from ml_workspace.comparison import evidence as evaluation
from ml_workspace.errors import WorkspaceError
from ml_workspace.intelligence import Answer, cite
from ml_workspace.retrieval import Claim

ARTIFACT = "scientific-evidence.v1.json"
ARTIFACTS = ("train.py", "reproduce.py", "manifest.json", "split.json", ARTIFACT)
QUERIES = {
    "can these runs be compared": "compare",
    "can these validation scores be pooled": "pool",
    "are these validation protocols equivalent": "protocol",
    "can permutation importance establish the outcome of retraining": "permutation",
}


class Permutation(Record):
    feature: str = Field(min_length=1, max_length=256)
    weights_fixed: bool


class ProtocolRecord(Record):
    version: int = Field(ge=1, le=1)
    run_id: str
    dataset_version_id: str
    split_digest: str
    validation_method: Literal["chronological", "randomized"] | None = None
    permutation: Permutation | None = None


class ScientificAnswer(Answer):
    claims: tuple[Claim, ...] = ()


def _finding(category, code, message):
    return Claim(
        "scientific",
        message,
        "abstain" if category == "refusal" else "supported",
        (),
        category=category,
        reason_code=code,
    )


def _declared(run, read):
    if not any(a["name"] == ARTIFACT for a in run["artifacts"]):
        return None
    method = read_record(run, read, ARTIFACT, ProtocolRecord)
    split = next((a for a in run["artifacts"] if a["name"] == "split.json"), None)
    if (
        method.run_id != run["id"]
        or method.dataset_version_id != run["dataset_version_id"]
        or split is None
        or method.split_digest != split["digest"]
    ):
        return None
    return method


def _pair_findings(topic, runs, read):
    report, records = compare_evidence(*runs, read)
    differences = report["differences"]
    # On invalid evidence the comparator returns reasons but no verified
    # differences. Never use an unavailable record as a scientific premise.
    if not report["comparable"] and not differences:
        return (), report
    declarations = tuple(_declared(run, read) for run in runs)
    methods = tuple(record.validation_method if record else None for record in declarations)
    different_methods = all(methods) and methods[0] != methods[1]
    if different_methods:
        explanation = _finding(
            "negative-explanation",
            "different-validation-methods",
            "One record declares chronological validation and the other randomized validation. "
            "The recorded protocols are different.",
        )
    elif "validation_rows" in differences and "dataset_digest" not in differences:
        left, right = (set(record[1].validation) for record in records)
        if left == right:
            explanation = _finding(
                "negative-explanation",
                "different-validation-order",
                "The verified splits contain the same validation rows in different orders. "
                "The recorded comparison contract requires matching row order.",
            )
        else:
            explanation = _finding(
                "negative-explanation",
                "different-validation-populations",
                "The verified splits identify different validation rows in the same dataset. "
                "These evaluation populations do not justify a single combined score.",
            )
    elif "dataset_digest" in differences:
        explanation = _finding(
            "negative-explanation",
            "evaluation-population-unverified",
            "The evaluations use different dataset snapshots. A shared evaluation population "
            "has not been verified.",
        )
    else:
        explanation = None

    if topic == "protocol" and not all(methods) and explanation is None:
        return (), report
    if topic == "pool":
        if explanation is None and report["comparable"]:
            explanation = _finding(
                "observation",
                "compatible-recorded-evaluations",
                "The verified records use the same validation rows and metric definitions.",
            )
        refusal = _finding(
            "refusal",
            "pooled-score-unavailable",
            "A single combined score requires an authoritative pooled evaluation.",
        )
        return ((explanation, refusal) if explanation else (refusal,)), report
    if explanation or not report["comparable"]:
        if explanation is None:
            return (), report
        return (
            explanation,
            _finding(
                "refusal",
                "comparison-ineligible",
                "Withhold the comparison because the required evidence differs.",
            ),
        ), report
    observation = (
        "The two runs use the same recorded validation method and the same validation rows."
        if topic == "protocol"
        else "Comparable validation evidence."
    )
    return (_finding("observation", "compatible-recorded-evaluations", observation),), report


def _permutation_findings(run, read):
    manifest, _, _ = evaluation(run, read)
    method = _declared(run, read)
    if (
        method is None
        or method.permutation is None
        or not method.permutation.weights_fixed
        or method.permutation.feature not in manifest.features
    ):
        return ()
    return (
        _finding(
            "negative-explanation",
            "fixed-weight-permutation",
            "The recorded permutation varies an input at inference with fixed weights. "
            "It does not establish the outcome of retraining after feature removal.",
        ),
        _finding(
            "refusal",
            "retraining-outcome-unavailable",
            "Withhold the retraining result until a separate refit has been evaluated.",
        ),
    )


def scientific_answer(service, key, topic, run_ids):
    """Resolve exact run IDs and emit only findings supported by read-only evidence."""
    missing = Answer(
        state="insufficient_evidence", message="Required scientific evidence is absent."
    )
    count = 1 if topic == "permutation" else 2
    if (
        topic not in QUERIES.values()
        or len(run_ids) != count
        or len(set(run_ids)) != count
        or any(not re.fullmatch("[a-f0-9]{32}", run) for run in run_ids)
    ):
        return missing
    try:
        runs = [service.run(r, artifact_names=ARTIFACTS) for r in run_ids]
        # Each reopen resolves fresh references. Only this answer shares the
        # bounded metadata projection already used to construct its citation.
        references = {
            (run["id"], artifact["name"]): artifact for run in runs for artifact in run["artifacts"]
        }

        def read(run_id, name):
            artifact = references[run_id, name]
            return service.store.read_verified(artifact["digest"], artifact["size_bytes"])

        if topic == "permutation":
            claims = _permutation_findings(runs[0], read)
            report = None
        else:
            claims, report = _pair_findings(topic, runs, read)
    except WorkspaceError:
        return missing
    if not claims:
        return missing

    state = "answered"
    if any(c.decision == "abstain" for c in claims):
        # Pooling can lack evidence even when the recorded evaluations agree.
        # A verified protocol difference replaces the compatibility finding above.
        if topic == "pool" and claims[0].reason_code == "compatible-recorded-evaluations":
            state = "unavailable"
        else:
            state = "incompatible"
    identity = "-".join((topic, *run_ids))
    binding = [
        [
            r["id"],
            r["dataset_version_id"],
            r["dataset_version"]["digest"],
            r["status"],
            r["metrics"],
            r["artifacts"],
        ]
        for r in runs
    ]
    item = cite(
        key,
        "scientific",
        identity,
        "Recorded scientific evidence",
        " ".join(c.value for c in claims),
        "science.v1",
        "#/compare?left=" + run_ids[0] + "&right=" + run_ids[1]
        if len(run_ids) == 2
        else "#/runs/" + run_ids[0],
        [topic, binding, report, [c.reason_code for c in claims]],
    )
    return ScientificAnswer(
        state=state,
        message=item.detail,
        items=[item],
        claims=tuple(replace(c, citations=(item.citation,)) for c in claims),
    )


def scientific_selector(key, citation):
    matched = re.fullmatch(
        r"([a-f0-9]{64})\.scientific\."
        r"(compare|pool|protocol|permutation)-([a-f0-9]{32})(?:-([a-f0-9]{32}))?\.[a-f0-9]{64}",
        citation,
    )
    if not matched or matched[1] != key:
        return None
    topic = matched[2]
    runs = tuple(r for r in matched.groups()[2:] if r is not None)
    if len(set(runs)) != (1 if topic == "permutation" else 2) or len(set(runs)) != len(runs):
        return None
    return topic, runs


def reopen_scientific(service, key, citation):
    selector = scientific_selector(key, citation)
    if selector is None:
        return None
    answer = scientific_answer(service, key, *selector)
    return next((item for item in answer.items if item.citation == citation), None)
