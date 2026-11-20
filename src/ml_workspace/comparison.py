"""Comparison of the recorded validation protocol shared by the two Wine baselines."""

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


def evidence(run: dict, read: ReadArtifact) -> tuple[Manifest, Split, dict]:
    if run["status"] != "COMPLETED":
        raise InvalidInput("Run must be completed.")
    artifacts = {entry["name"]: entry for entry in run["artifacts"]}

    def parse(name, schema):
        if name not in artifacts:
            raise InvalidInput(f"Missing {name}.")
        if artifacts[name]["size_bytes"] > 1024 * 1024:
            raise InvalidInput(f"{name} exceeds the 1 MiB evidence limit.")
        try:
            return schema.model_validate_json(read(run["id"], name))
        except ValidationError as error:
            raise InvalidInput(f"Invalid or unsupported {name}.") from error

    manifest = parse("manifest.json", Manifest)
    split = parse("split.json", Split)
    if (
        manifest.dataset_version_id != run["dataset_version_id"]
        or manifest.dataset_digest != run["dataset_version"]["digest"]
        or split.dataset_digest != manifest.dataset_digest
    ):
        raise InvalidInput("Dataset identity disagrees with the recorded evidence.")
    indices = split.train + split.validation + split.test
    if split.index_base != 0 or set(indices) != set(range(len(indices))):
        raise InvalidInput("Split rows must partition consecutive zero-based row positions.")
    if len(set(manifest.evaluation.labels)) != len(manifest.evaluation.labels):
        raise InvalidInput("Duplicate evaluation labels.")
    if any(key not in run["metrics"] or not 0 <= run["metrics"][key] <= 1 for key in METRICS):
        raise InvalidInput("Missing or invalid validation accuracy or macro-F1.")
    source = "reproduce.py" if run.get("parent_run_id") else "train.py"
    if source not in artifacts:
        raise InvalidInput(f"Missing {source}.")
    return manifest, split, artifacts[source]


def compare(left: dict, right: dict, read: ReadArtifact) -> dict:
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
    return {
        "left": {"id": left["id"], "metrics": left["metrics"]},
        "right": {"id": right["id"], "metrics": right["metrics"]},
        "comparable": not reasons,
        "reasons": reasons,
        "differences": differences,
        "delta_right_minus_left": {}
        if reasons
        else {key: right["metrics"][key] - left["metrics"][key] for key in METRICS},
    }
