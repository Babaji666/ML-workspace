"""Read-only views of recorded validation evidence. Never load estimator binaries."""

import csv
import hashlib
import io
from dataclasses import dataclass

from ml_workspace.errors import IntegrityFailure, InvalidInput, NotFound
from ml_workspace.predictions import (
    PREDICTIONS_ARTIFACT,
    PredictionRow,
    ValidationPredictions,
    read_validation_predictions,
)
from ml_workspace.service import WorkspaceService

MIB = 1024 * 1024


def _verified_bytes(service: WorkspaceService, entry: dict, limit: int) -> bytes:
    if entry["size_bytes"] > limit:
        raise InvalidInput(f"Recorded evidence exceeds the {limit // MIB} MiB explorer limit.")
    path = service.store.path(entry["digest"])
    try:
        with path.open("rb") as handle:
            content = handle.read(entry["size_bytes"] + 1)
    except FileNotFoundError as error:
        raise IntegrityFailure("Recorded evidence is missing from storage.") from error
    if (
        len(content) != entry["size_bytes"]
        or hashlib.sha256(content).hexdigest() != entry["digest"]
    ):
        raise IntegrityFailure("Recorded evidence failed its size or digest check.")
    return content


def class_statistics(labels: list[int], matrix: list[list[int]]) -> list[dict]:
    result = []
    for index, label in enumerate(labels):
        support = sum(matrix[index])
        predicted = sum(row[index] for row in matrix)
        correct = matrix[index][index]
        result.append(
            {
                "label": label,
                "support": support,
                "precision": correct / predicted if predicted else None,
                "recall": correct / support if support else None,
                "f1": 2 * correct / (support + predicted) if support + predicted else None,
            }
        )
    return result


@dataclass
class PredictionEvidence:
    record: ValidationPredictions
    dataset: bytes
    digest: str
    feature_names: tuple[str, ...] | None = None

    def item(self, row: PredictionRow) -> dict:
        return {
            "row_index": row.row_index,
            "observed": row.observed,
            "predicted": row.predicted,
            "reference": (
                f"mlw:run:{self.record.run_id}:sha256:{self.digest}:validation:{row.row_index}"
            ),
        }

    def page(
        self, limit: int, offset: int, outcome: str, actual: int | None, predicted: int | None
    ) -> dict:
        labels = self.record.labels
        positions = {label: index for index, label in enumerate(labels)}
        if any(label is not None and label not in positions for label in (actual, predicted)):
            raise InvalidInput("Unknown evaluation class.")
        matrix = [[0] * len(labels) for _ in labels]
        items = []
        total = 0
        for row in self.record.rows:
            matrix[positions[row.observed]][positions[row.predicted]] += 1
            if (
                (actual is not None and row.observed != actual)
                or (predicted is not None and row.predicted != predicted)
                or (outcome == "correct" and row.observed != row.predicted)
                or (outcome == "incorrect" and row.observed == row.predicted)
            ):
                continue
            if offset <= total < offset + limit:
                items.append(self.item(row))
            total += 1
        classes = class_statistics(labels, matrix)
        count = self.record.row_count
        return {
            "available": True,
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
            "summary": {
                "labels": labels,
                "row_count": count,
                "matrix": matrix,
                "classes": classes,
                "accuracy": sum(matrix[i][i] for i in range(len(labels))) / count,
                "macro_f1": sum(c["f1"] or 0.0 for c in classes) / len(labels),
            },
        }

    def detail(self, index: int) -> dict:
        row = next((r for r in self.record.rows if r.row_index == index), None)
        if row is None:
            raise NotFound("Row is outside the recorded validation evidence.")
        reader = csv.reader(io.StringIO(self.dataset.decode("utf-8-sig"), newline=""))
        columns = next(reader)
        values = next(values for position, values in enumerate(reader) if position == index)
        features = dict(zip(columns[:-1], values[:-1], strict=True))
        if self.feature_names is not None:
            mapping = dict(zip(columns, values, strict=True))
            features = {name: mapping[name] for name in self.feature_names}
        return {
            **self.item(row),
            "labels": self.record.labels,
            "probabilities": row.probabilities,
            "features": features,
        }


def load_predictions(service: WorkspaceService, run: dict) -> PredictionEvidence | None:
    artifacts = {entry["name"]: entry for entry in run["artifacts"]}
    if run["status"] != "COMPLETED" or PREDICTIONS_ARTIFACT not in artifacts:
        return None
    dataset = _verified_bytes(service, run["dataset_version"], 8 * MIB)

    def read(_run_id: str, name: str) -> bytes:
        return _verified_bytes(service, artifacts[name], MIB)

    record = read_validation_predictions(run, read, dataset, max_classes=64)
    return PredictionEvidence(record, dataset, artifacts[PREDICTIONS_ARTIFACT]["digest"])
