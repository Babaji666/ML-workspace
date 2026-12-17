"""Paired observations from verified validation evidence, scoped to one read request."""

import math
from typing import Literal

from ml_workspace.comparison import compare
from ml_workspace.errors import InvalidInput, NotFound
from ml_workspace.prediction_explorer import MIB, PredictionEvidence, _verified_bytes
from ml_workspace.predictions import PREDICTIONS_ARTIFACT, read_validation_predictions

Outcome = Literal[
    "all", "both_correct", "left_only_correct", "right_only_correct", "both_incorrect"
]
LabelMatch = Literal["all", "same", "different"]


def correctness(observed, left, right):
    if left == observed:
        return "both_correct" if right == observed else "left_only_correct"
    return "right_only_correct" if right == observed else "both_incorrect"


def probability_map(labels, vector):
    if len(set(labels)) != len(labels) or (vector is not None and len(vector) != len(labels)):
        raise InvalidInput("Ambiguous probability classes.")
    return dict.fromkeys(labels) if vector is None else dict(zip(labels, vector, strict=True))


def paired_predictions(
    service,
    left,
    right,
    *,
    limit=10,
    offset=0,
    label_match="different",
    outcome="all",
    index=None,
    include_class_labels=False,
):
    if left == right:
        raise InvalidInput("Choose two different runs.")
    runs = [service.run(left), service.run(right)]
    entries = {run["id"]: {a["name"]: a for a in run["artifacts"]} for run in runs}
    cache = {}

    def content(entry, cap):
        key = (entry["digest"], entry["size_bytes"], cap)
        if key not in cache:
            cache[key] = _verified_bytes(service, entry, cap)
        return cache[key]

    def read(run_id, name):
        return content(entries[run_id][name], MIB)

    from ml_workspace.service import STUDIO_KEY
    from ml_workspace.studio_comparison import studio_pair

    studio = all(STUDIO_KEY in run["parameters"] for run in runs)
    if studio:
        report, records = studio_pair(service, *runs)
    else:
        report = compare(*runs, read)
    identity = {"left_id": left, "right_id": right}
    if not report["comparable"]:
        return {**identity, "state": "incompatible", "reasons": report["reasons"]}
    if studio:
        evidence = [item for _, item, _ in records]
        missing = [
            side
            for side, (_, item, canonical) in zip(("left", "right"), records, strict=True)
            if item is None or (not canonical and not include_class_labels)
        ]
    else:
        missing = [
            side
            for side, run in zip(("left", "right"), runs, strict=True)
            if PREDICTIONS_ARTIFACT not in entries[run["id"]]
        ]
        evidence = []
        for run in runs:
            entry = entries[run["id"]].get(PREDICTIONS_ARTIFACT)
            if entry is not None:
                dataset = content(run["dataset_version"], 8 * MIB)
                record = read_validation_predictions(run, read, dataset, max_classes=64)
                evidence.append(PredictionEvidence(record, dataset, entry["digest"]))
    if missing:
        return {**identity, "state": "unavailable", "missing": missing}
    a, b = evidence
    if studio and include_class_labels:
        identity["class_labels"] = dict(
            zip(map(str, a.record.labels), records[0][0]["classes"], strict=True)
        )
    summary = dict(
        validation_rows=a.record.row_count,
        different_predicted_labels=0,
        different_correctness=0,
        both_correct=0,
        left_only_correct=0,
        right_only_correct=0,
        both_incorrect=0,
    )
    total = 0
    items = []
    detail = None
    if a.record.row_count != b.record.row_count or a.record.labels != b.record.labels:
        raise InvalidInput("Paired evaluation definitions disagree.")
    for x, y in zip(a.record.rows, b.record.rows, strict=True):
        if x.row_index != y.row_index or x.observed != y.observed:
            raise InvalidInput("Paired row identities disagree.")
        category = correctness(x.observed, x.predicted, y.predicted)
        differs = x.predicted != y.predicted
        summary[category] += 1
        summary["different_predicted_labels"] += differs
        summary["different_correctness"] += category in ("left_only_correct", "right_only_correct")
        if index is not None:
            if index != x.row_index:
                continue
        else:
            if outcome not in ("all", category) or label_match not in (
                "all",
                "different" if differs else "same",
            ):
                continue
            total += 1
            if not offset < total <= offset + limit:
                continue
        item = {
            "row_index": x.row_index,
            "observed": x.observed,
            "outcome": category,
            "labels_differ": differs,
            "left": a.item(x),
            "right": b.item(y),
        }
        if index is None:
            items.append(item)
        else:
            p = probability_map(a.record.labels, x.probabilities)
            q = probability_map(b.record.labels, y.probabilities)
            detail = {
                **item,
                "features": a.detail(index)["features"],
                "probabilities": [
                    {"label": label, "left": p[label], "right": q[label]}
                    for label in a.record.labels
                ],
            }
    delta = (summary["right_only_correct"] - summary["left_only_correct"]) / summary[
        "validation_rows"
    ]
    # Each independently reconciled saved accuracy can differ by up to 1e-12.
    if not math.isclose(
        delta,
        report["delta_right_minus_left"]["validation_accuracy"],
        rel_tol=0,
        abs_tol=2e-12 + 2 * math.ulp(1.0),
    ):
        raise InvalidInput("Paired correctness disagrees with the recorded accuracy delta.")
    if index is not None:
        if detail is None:
            raise NotFound("Row is outside the recorded validation evidence.")
        return {**identity, "state": "available", **detail}
    return {
        **identity,
        "state": "available",
        "summary": summary,
        "total": total,
        "items": items,
        "limit": limit,
        "offset": offset,
    }
