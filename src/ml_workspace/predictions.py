"""Versioned validation predictions for the supported classification recipes."""

import csv
import hashlib
import io
import math
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from ml_workspace.comparison import (
    METRICS,
    Manifest,
    ReadArtifact,
    Record,
    Split,
    read_manifest,
    read_record,
    read_split,
)
from ml_workspace.errors import InvalidInput

PREDICTIONS_ARTIFACT = "validation-predictions.v1.json"
BOUND_ARTIFACTS = ("model.pkl", "manifest.json", "split.json")
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Probability = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class PredictionRow(Record):
    row_index: int = Field(ge=0)
    observed: int
    predicted: int
    probabilities: list[Probability] | None = None


class ValidationPredictions(Record):
    schema_version: int = Field(ge=1, le=1)
    run_id: str
    dataset_version_id: str
    dataset_digest: Digest
    artifact_digests: dict[str, Digest]
    partition: Literal["validation"]
    index_base: int = Field(ge=0, le=0)
    target: str
    labels: list[int] = Field(min_length=1)
    row_count: int = Field(ge=1)
    rows: list[PredictionRow]


def _artifact_digests(run: dict) -> dict[str, str]:
    digests = {entry["name"]: entry["digest"] for entry in run["artifacts"]}
    if any(name not in digests for name in BOUND_ARTIFACTS):
        raise InvalidInput("Missing artifact bound to the validation predictions.")
    return {name: digests[name] for name in BOUND_ARTIFACTS}


SnapshotObserver = Callable[[int, list[str]], None]


def _validate_observed(
    record: ValidationPredictions,
    dataset: bytes,
    columns: list[str],
    size: int,
    observe: SnapshotObserver | None,
) -> None:
    if hashlib.sha256(dataset).hexdigest() != record.dataset_digest:
        raise InvalidInput("Dataset bytes disagree with the validation predictions.")
    expected = {row.row_index: row.observed for row in record.rows}
    count = 0
    try:
        source = csv.reader(io.TextIOWrapper(io.BytesIO(dataset), encoding="utf-8-sig", newline=""))
        if next(source, None) != columns:
            raise InvalidInput("Dataset columns disagree with the validation predictions.")
        for index, row in enumerate(source):
            count += 1
            if len(row) != len(columns):
                raise InvalidInput("Dataset row width disagrees with the recorded columns.")
            if index in expected and float(row[-1]) != expected[index]:
                raise InvalidInput("Observed class disagrees with the dataset snapshot.")
            if observe is not None:
                observe(index, row)
    except (UnicodeError, csv.Error, ValueError) as error:
        raise InvalidInput("Invalid classification snapshot.") from error
    if count != size:
        raise InvalidInput("Dataset row count disagrees with the saved split.")


def _validate_metrics(record: ValidationPredictions, metrics: dict) -> None:
    counts = Counter((row.observed, row.predicted) for row in record.rows)
    correct = sum(counts[label, label] for label in record.labels)
    f1 = []
    for label in record.labels:
        denominator = sum(
            count * ((observed == label) + (predicted == label))
            for (observed, predicted), count in counts.items()
        )
        f1.append(2 * counts[label, label] / denominator if denominator else 0.0)
    expected = (correct / record.row_count, sum(f1) / len(f1))
    for name, value in zip(METRICS, expected, strict=True):
        reported = metrics.get(name)
        if reported is None or not math.isclose(reported, value, rel_tol=0, abs_tol=1e-12):
            raise InvalidInput(f"Validation predictions disagree with recorded {name}.")


def _validate(
    record: ValidationPredictions,
    run: dict,
    manifest: Manifest,
    split: Split,
    dataset: bytes,
    observe: SnapshotObserver | None = None,
) -> None:
    if (
        record.run_id != run["id"]
        or record.dataset_version_id != manifest.dataset_version_id
        or record.dataset_digest != manifest.dataset_digest
        or record.artifact_digests != _artifact_digests(run)
        or record.target != manifest.target
        or record.partition != manifest.evaluation.split
        or record.labels != manifest.evaluation.labels
    ):
        raise InvalidInput("Validation predictions disagree with the run or evaluation identity.")
    if (
        record.row_count != len(split.validation)
        or [row.row_index for row in record.rows] != split.validation
    ):
        raise InvalidInput("Prediction rows must match the saved validation rows in order.")
    labels = set(record.labels)
    has_probabilities = record.rows[0].probabilities is not None
    for row in record.rows:
        if row.observed not in labels or row.predicted not in labels:
            raise InvalidInput("Prediction row contains an undeclared class.")
        probabilities = row.probabilities
        if (probabilities is not None) != has_probabilities or (
            probabilities is not None
            and (
                len(probabilities) != len(labels)
                or not math.isclose(sum(probabilities), 1, rel_tol=0, abs_tol=1e-9)
            )
        ):
            raise InvalidInput("Invalid validation probabilities or class alignment.")
    _validate_observed(
        record,
        dataset,
        [*manifest.features, manifest.target],
        len(split.train) + len(split.validation) + len(split.test),
        observe,
    )
    _validate_metrics(record, run["metrics"])


def read_validation_predictions(
    run: dict,
    read: ReadArtifact,
    dataset: bytes,
    *,
    max_classes: int | None = None,
    definition: tuple[Manifest, Split] | None = None,
    observe: SnapshotObserver | None = None,
) -> ValidationPredictions:
    """Verify recorded evidence using a verified blob reader and snapshot bytes."""
    if run["status"] != "COMPLETED":
        raise InvalidInput("Validation predictions require a completed run.")
    record = read_record(run, read, PREDICTIONS_ARTIFACT, ValidationPredictions)
    if max_classes is not None and len(record.labels) > max_classes:
        raise InvalidInput(f"The explorer supports at most {max_classes} recorded classes.")
    manifest, split = (
        definition if definition is not None else (read_manifest(run, read), read_split(run, read))
    )
    _validate(record, run, manifest, split, dataset, observe)
    return record


def log_validation_predictions(
    client, run_id: str, folder: Path, dataset: bytes, observed, predicted, probabilities
) -> None:
    """Upload verified evidence before the tracked run can finish successfully."""
    run = client.get_run(run_id)
    read = client.artifact_bytes
    manifest, split = read_manifest(run, read), read_split(run, read)
    record = ValidationPredictions(
        schema_version=1,
        run_id=run_id,
        dataset_version_id=manifest.dataset_version_id,
        dataset_digest=manifest.dataset_digest,
        artifact_digests=_artifact_digests(run),
        partition="validation",
        index_base=0,
        target=manifest.target,
        labels=manifest.evaluation.labels,
        row_count=len(split.validation),
        rows=[
            PredictionRow(
                row_index=index, observed=actual, predicted=label, probabilities=probability
            )
            for index, actual, label, probability in zip(
                split.validation,
                observed.tolist(),
                predicted.tolist(),
                probabilities.tolist(),
                strict=True,
            )
        ],
    )
    _validate(record, run, manifest, split, dataset)
    destination = folder / PREDICTIONS_ARTIFACT
    destination.write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8")
    client.log_artifact(run_id, destination)
