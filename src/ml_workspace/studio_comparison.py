"""Read-only adaptation of Studio classification v1 validation evidence."""

import csv
import json
import math
import re
from collections import Counter
from uuid import UUID

from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.comparison import METRICS, comparison_report
from ml_workspace.errors import InvalidInput, NotFound
from ml_workspace.prediction_explorer import PredictionEvidence, _verified_bytes
from ml_workspace.predictions import PredictionRow, ValidationPredictions
from ml_workspace.service import STUDIO_KEY
from ml_workspace.studio_recipes import (
    EVIDENCE_NAME,
    MAX_CLASSES,
    MAX_DATA,
    MAX_EVIDENCE,
    StudioConfig,
)
from ml_workspace.studio_runs import (
    get_job,
    validate_evidence,
    validate_history,
    validation_protocol,
)


def parse(raw):
    text = raw.decode("utf-8")
    check_depth(text)
    return json.loads(text, object_pairs_hook=unique_fields)


def validate_metric_denominators(labels, validation, metrics):
    """Check recorded metric bounds, without reconstructing missing predictions."""
    count = len(validation)
    accuracy = metrics["validation_accuracy"]
    correct = round(accuracy * count)
    if not math.isclose(correct / count, accuracy, rel_tol=0, abs_tol=1e-12):
        raise InvalidInput("Accuracy disagrees with the validation count.")
    classes = set(labels)
    if len(classes) > 2:
        supports = Counter(labels[i] for i in validation)
        errors = count - correct
        # Every per-class FP + FN is at most the total error count.
        lower = 2 * correct / (len(classes) * (2 * max(supports.values()) + errors))
        # At zero errors all supported classes have F1 = 1.
        if errors == 0:
            lower = 1.0
        macro = metrics["validation_f1_macro"]
        if macro < lower - 1e-12 or (not correct and macro > 1e-12):
            raise InvalidInput("Macro-F1 disagrees with validation correctness.")
        return
    first_label = min(classes)
    zeros = sum(labels[i] == first_label for i in validation)
    errors = count - correct
    # In a binary matrix, FP + FN equals the total error count for either class.
    for first in range(max(0, correct - (count - zeros)), min(correct, zeros) + 1):
        second = correct - first
        macro = first / (2 * first + errors) + second / (2 * second + errors)
        if math.isclose(macro, metrics["validation_f1_macro"], rel_tol=0, abs_tol=1e-12):
            return
    raise InvalidInput("Macro-F1 disagrees with validation class supports.")


def read_studio(service, run, content, *, row_index=None):
    job = get_job(service, UUID(run["id"]))
    claim = run["parameters"][STUDIO_KEY]
    config = StudioConfig.model_validate_json(claim).resolved()
    if (
        job["status"] != "COMPLETED"
        or run["status"] != "COMPLETED"
        or json.loads(job["value_json"]) != claim
        or job["run_id"] != run["id"]
        or UUID(config["operation_id"]).hex != run["id"]
        or config["dataset_version_id"] != run["dataset_version_id"]
    ):
        raise InvalidInput("Requires a completed Studio classification v1 run.")
    entries = {a["name"]: a for a in run["artifacts"]}
    entry = entries[EVIDENCE_NAME]
    data = content(run["dataset_version"], MAX_DATA)
    doc = parse(content(entry, MAX_EVIDENCE))
    if config["recipe"] in ("ridge", "kmeans"):
        body = dict(doc)
        if (
            body.pop("run_id") != run["id"]
            or body.pop("dataset_digest") != run["dataset_version"]["digest"]
            or body.pop("model_digest") != entries["model.pkl"]["digest"]
        ):
            raise InvalidInput("Invalid Studio provenance.")
        matrix = validate_evidence(data, config, body)
        if config["recipe"] == "kmeans":
            if row_index is not None:
                raise InvalidInput("No validation rows for exploratory clustering.")
            if run["metrics"] != {k: v for k, v in body["metrics"].items() if v is not None}:
                raise InvalidInput("Invalid clustering metrics.")
            return doc, None, False
        if row_index is not None:
            if row_index not in body["split"]["validation"]:
                raise InvalidInput("Select a recorded validation row.")
            doc["inspection"] = {"index": row_index, "values": matrix[row_index]}
        if {k: v for k, v in body["metrics"].items() if v is not None} != run["metrics"]:
            raise InvalidInput("Invalid recorded regression metrics.")
        return doc, None, False
    required = {
        "schema_version",
        "recipe_revision",
        "task",
        "recipe",
        "preprocessing",
        "features",
        "target",
        "seed",
        "parameters",
        "classes",
        "split",
        "metrics",
        "environment",
        "run_id",
        "dataset_digest",
        "model_digest",
    }
    if (
        type(doc) is not dict
        or set(doc) - {"predictions"}
        != (required | ({"history"} if config["recipe"] == "sgd" else set()))
        or doc["run_id"] != run["id"]
        or doc["dataset_digest"] != run["dataset_version"]["digest"]
        or doc["model_digest"] != entries["model.pkl"]["digest"]
        or doc["metrics"] != run["metrics"]
        or set(run["metrics"]) != set(METRICS)
        or any(type(v) not in (float, int) or not 0 <= v <= 1 for v in doc["metrics"].values())
        or type(doc["environment"]) is not dict
        or not all(isinstance(v, str) and v for v in doc["environment"].values())
        or type(doc["classes"]) is not list
        or not 2 <= len(doc["classes"]) <= MAX_CLASSES
        or any(type(label) is not str for label in doc["classes"])
        or len(set(doc["classes"])) != len(doc["classes"])
        or any(type(doc[k]) is not int for k in ("schema_version", "recipe_revision", "seed"))
        or any(type(v) is not int for v in doc["parameters"].values())
        or any(type(i) is not int for part in doc["split"].values() for i in part)
    ):
        raise InvalidInput("Unsupported or inconsistent Studio evaluation identity.")
    for row in doc.get("predictions", []):
        if (
            set(row) != {"index", "observed", "predicted", "probabilities"}
            or type(row["index"]) is not int
            or type(row["probabilities"]) is not list
            or len(row["probabilities"]) != len(doc["classes"])
            or any(
                type(p) not in (float, int) or not math.isfinite(p) for p in row["probabilities"]
            )
            or row["predicted"]
            != doc["classes"][row["probabilities"].index(max(row["probabilities"]))]
        ):
            raise InvalidInput("Invalid Studio prediction.")
    if "predictions" not in doc:
        labels, split, _ = validation_protocol(data, config, doc)
        validate_metric_denominators(labels, split["validation"], doc["metrics"])
        validate_history(config, doc, doc["metrics"])
        return doc, None, False
    validate_evidence(data, config, doc)
    if row_index is not None:
        from ml_workspace.studio_recipes import read_inputs

        if row_index not in doc["split"]["validation"]:
            raise InvalidInput("Select a recorded validation row.")
        matrix, _ = read_inputs(data, config)
        doc["inspection"] = {"index": row_index, "values": matrix[row_index]}
    classes = doc["classes"]
    canonical = all(
        re.fullmatch(r"0|-?[1-9][0-9]*", label) and abs(int(label)) <= 2**53 - 1
        for label in classes
    )
    codes = [int(label) for label in classes] if canonical else list(range(len(classes)))
    code_by_label = dict(zip(classes, codes, strict=True))
    rows = [
        PredictionRow(
            row_index=r["index"],
            observed=code_by_label[r["observed"]],
            predicted=code_by_label[r["predicted"]],
            probabilities=r["probabilities"],
        )
        for r in doc["predictions"]
    ]
    record = ValidationPredictions(
        schema_version=1,
        run_id=run["id"],
        dataset_version_id=run["dataset_version_id"],
        dataset_digest=doc["dataset_digest"],
        artifact_digests={EVIDENCE_NAME: entry["digest"]},
        partition="validation",
        index_base=0,
        target=doc["target"],
        labels=codes,
        row_count=len(rows),
        rows=rows,
    )
    return (
        doc,
        PredictionEvidence(record, data, entry["digest"], tuple(config["features"])),
        canonical,
    )


def studio_pair(service, left, right):
    cache = {}

    def content(entry, limit):
        key = entry["digest"], entry["size_bytes"], limit
        if key not in cache:
            cache[key] = _verified_bytes(service, entry, limit)
        return cache[key]

    reasons = []
    differences = {}
    pair = []
    for run in (left, right):
        try:
            pair.append(read_studio(service, run, content))
        except (
            InvalidInput,
            NotFound,
            KeyError,
            ValueError,
            TypeError,
            AttributeError,
            OverflowError,
            csv.Error,
        ):
            reasons.append(
                f"Run {run['id']}: unavailable or invalid clustering evidence."
                if run["parameters"].get("model") == "kmeans"
                else f"Run {run['id']}: unavailable or invalid Studio regression v1 evidence."
                if run["parameters"].get("model") == "ridge"
                else f"Run {run['id']}: unavailable or invalid Studio classification v1 evidence."
            )
    if not reasons:
        a, b = (item[0] for item in pair)
        for field in (
            "task",
            "dataset_version_id",
            "dataset_digest",
            "target",
            "features",
            "split",
            "seed",
            "recipe",
            "parameters",
            "environment",
        ):
            x, y = (
                (left[field], right[field])
                if field == "dataset_version_id"
                else (a[field], b[field])
            )
            if x != y:
                differences[field] = {"left": x, "right": y}
                if field == "seed" and a["task"] == b["task"] == "clustering":
                    continue
                if field not in ("recipe", "parameters", "environment"):
                    reasons.append(f"Different {field}.")
    if not reasons and a["task"] == "clustering":
        from ml_workspace.studio_clusters import ari

        keys = tuple(k for k in a["metrics"] if k in left["metrics"] and k in right["metrics"])
        result = comparison_report(left, right, reasons, differences, keys)
        result["adjusted_rand_index"] = ari(a["assignments"], b["assignments"])
        return result, pair
    keys = METRICS
    if not reasons and a["task"] == "regression":
        keys = tuple(k for k in a["metrics"] if k in left["metrics"] and k in right["metrics"])
    return comparison_report(left, right, reasons, differences, keys), pair
