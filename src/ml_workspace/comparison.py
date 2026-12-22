"""Comparison of the recorded validation protocol shared by the two Wine baselines."""

import json
from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ml_workspace.errors import InvalidInput

ReadArtifact = Callable[[str, str], bytes]
METRICS = ("validation_accuracy", "validation_f1_macro")


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Evaluation(Record):
    split: Literal["validation"]
    labels: list[int] = Field(min_length=1)
    f1_average: Literal["macro"]


class Manifest(Record):
    dataset_version_id: str
    dataset_digest: str
    features: list[str] = Field(min_length=1)
    target: str
    seed: int
    evaluation: Evaluation
    classifier: str
    parameters: dict
    preprocessing: str
    preprocessing_parameters: dict
    python: str = Field(min_length=1)
    platform: str = Field(min_length=1)
    packages: dict[str, str] = Field(min_length=1)


class Split(Record):
    dataset_digest: str
    index_base: int
    train: list[int] = Field(min_length=1)
    validation: list[int] = Field(min_length=1)
    test: list[int] = Field(min_length=1)


def read_record(run: dict, read: ReadArtifact, name: str, schema):
    artifact = next((entry for entry in run["artifacts"] if entry["name"] == name), None)
    if artifact is None:
        raise InvalidInput(f"Missing {name}.")
    if artifact["size_bytes"] > 1024 * 1024:
        raise InvalidInput(f"{name} exceeds the 1 MiB evidence limit.")
    try:
        return schema.model_validate_json(read(run["id"], name))
    except ValidationError as error:
        raise InvalidInput(f"Invalid or unsupported {name}.") from error


def read_manifest(run: dict, read: ReadArtifact) -> Manifest:
    manifest = read_record(run, read, "manifest.json", Manifest)
    if (
        manifest.dataset_version_id != run["dataset_version_id"]
        or manifest.dataset_digest != run["dataset_version"]["digest"]
    ):
        raise InvalidInput("Dataset identity disagrees with the recorded evidence.")
    if len(set(manifest.evaluation.labels)) != len(manifest.evaluation.labels):
        raise InvalidInput("Duplicate evaluation labels.")
    # Uploaded estimator settings can contain nested numbers. The API returns strict JSON.
    try:
        json.dumps([manifest.parameters, manifest.preprocessing_parameters], allow_nan=False)
    except ValueError as error:
        raise InvalidInput("Non-finite numeric settings in manifest.json.") from error
    return manifest


def read_split(run: dict, read: ReadArtifact) -> Split:
    split = read_record(run, read, "split.json", Split)
    if split.dataset_digest != run["dataset_version"]["digest"]:
        raise InvalidInput("Dataset identity disagrees with the recorded evidence.")
    indices = split.train + split.validation + split.test
    if split.index_base != 0 or set(indices) != set(range(len(indices))):
        raise InvalidInput("Split rows must partition consecutive zero-based row positions.")
    return split


def source_for_evaluation(run: dict) -> dict:
    if run["status"] != "COMPLETED":
        raise InvalidInput("Run must be completed.")
    if any(key not in run["metrics"] or not 0 <= run["metrics"][key] <= 1 for key in METRICS):
        raise InvalidInput("Missing or invalid validation accuracy or macro-F1.")
    source = "reproduce.py" if run.get("parent_run_id") else "train.py"
    artifact = next((entry for entry in run["artifacts"] if entry["name"] == source), None)
    if artifact is None:
        raise InvalidInput(f"Missing {source}.")
    return artifact


def evidence(run: dict, read: ReadArtifact) -> tuple[Manifest, Split, dict]:
    if run["status"] != "COMPLETED":
        raise InvalidInput("Run must be completed.")
    return read_manifest(run, read), read_split(run, read), source_for_evaluation(run)


def compare(left: dict, right: dict, read: ReadArtifact) -> dict:
    return compare_evidence(left, right, read)[0]


def compare_evidence(left: dict, right: dict, read: ReadArtifact):
    """Return the public report and already validated input evidence."""
    reasons = []
    differences = {}
    records = []
    for run in (left, right):
        try:
            records.append(evidence(run, read))
        except InvalidInput as error:
            reasons.append(f"Run {run['id']}: {error}")
    if len(records) == 2:
        (a, split_a, code_a), (b, split_b, code_b) = records
        fields = (
            "dataset_digest",
            "dataset_version_id",
            "target",
            "features",
            "evaluation",
            "classifier",
            "parameters",
            "seed",
            "preprocessing",
            "preprocessing_parameters",
            "python",
            "platform",
            "packages",
        )
        for key in fields:
            first, second = getattr(a, key), getattr(b, key)
            if first != second:
                differences[key] = {"left": first, "right": second}
        for key in ("train", "validation", "test"):
            if getattr(split_a, key) != getattr(split_b, key):
                differences[f"{key}_rows"] = "Row positions or order differ."
        if code_a["digest"] != code_b["digest"]:
            differences["code_digest"] = {"left": code_a["digest"], "right": code_b["digest"]}
        # Require the same recorded partitions so both fits have the same data opportunity.
        for key in (
            "dataset_digest",
            "target",
            "evaluation",
            "train_rows",
            "validation_rows",
            "test_rows",
        ):
            if key in differences:
                reasons.append(f"Different {key}.")
    return comparison_report(left, right, reasons, differences), tuple(records)


def comparison_report(left, right, reasons, differences, metrics=METRICS):
    return {
        "left": {"id": left["id"], "metrics": left["metrics"]},
        "right": {"id": right["id"], "metrics": right["metrics"]},
        "comparable": not reasons,
        "reasons": reasons,
        "differences": differences,
        "delta_right_minus_left": {}
        if reasons
        else {key: right["metrics"][key] - left["metrics"][key] for key in metrics},
    }
