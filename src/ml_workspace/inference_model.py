"""Bounded numerical evidence for the qualified Wine decision tree."""

import json
import math
import struct
from dataclasses import dataclass, field
from functools import cache
from typing import Annotated, Literal

from pydantic import Field, ValidationError

from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.comparison import Record, read_manifest, read_split, source_for_evaluation
from ml_workspace.errors import InvalidInput, NotFound
from ml_workspace.prediction_explorer import MIB, PredictionEvidence, _verified_bytes
from ml_workspace.predictions import (
    PREDICTIONS_ARTIFACT,
    Digest,
    Probability,
    read_validation_predictions,
)
from ml_workspace.service import WorkspaceService

EXPORT_NAME = "inference-model.v1.json"
MAX_EXPORT_BYTES = 64 * 1024
EVALUATOR_REVISION = "wine-tree-numeric-v1"
ABS_PROBABILITY_TOLERANCE = 1e-12
FEATURES = (
    "alcohol",
    "malic_acid",
    "ash",
    "alcalinity_of_ash",
    "magnesium",
    "total_phenols",
    "flavanoids",
    "nonflavanoid_phenols",
    "proanthocyanins",
    "color_intensity",
    "hue",
    "od280/od315_of_diluted_wines",
    "proline",
)
LABELS = (0, 1, 2)
_BINDINGS = ("manifest.json", "split.json", "model.pkl", PREDICTIONS_ARTIFACT)
_FINITE = Annotated[float, Field(allow_inf_nan=False)]
_THREE_PROBABILITIES = Annotated[list[Probability], Field(min_length=3, max_length=3)]


# Recorded settings from the independently qualified scikit-learn build.
# Compare recorded metadata without importing an ML runtime in the reader.
_QUALIFIED_PARAMETERS = {
    "ccp_alpha": 0.0,
    "class_weight": None,
    "criterion": "gini",
    "max_depth": 3,
    "max_features": None,
    "max_leaf_nodes": None,
    "min_impurity_decrease": 0.0,
    "min_samples_leaf": 1,
    "min_samples_split": 2,
    "min_weight_fraction_leaf": 0.0,
    "monotonic_cst": None,
    "random_state": 42,
    "splitter": "best",
}
_QUALIFIED_PACKAGES = {
    "scikit-learn": "1.9.1",
    "numpy": "2.5.5",
    "scipy": "1.18.1",
    "joblib": "1.6.0",
    "threadpoolctl": "3.8.0",
}
_QUALIFIED_PYTHON = "3.12.10"
_QUALIFIED_PLATFORM = "Windows-11-10.0.26300-SP0"


class UnqualifiedTreeProfile(InvalidInput):
    """The verified Wine evidence is outside the tested training profile."""


class TrainingRange(Record):
    min: _FINITE
    max: _FINITE


class Branch(Record):
    kind: Literal["branch"]
    feature: int = Field(ge=0, lt=13)
    threshold: _FINITE
    left: int = Field(ge=0, lt=15)
    right: int = Field(ge=0, lt=15)


class Leaf(Record):
    kind: Literal["leaf"]
    probabilities: _THREE_PROBABILITIES


class TreeExport(Record):
    format: Literal["inference-model"]
    schema_version: int = Field(ge=1, le=1)
    family: Literal["wine-decision-tree"]
    algorithm: Literal["binary32-features-binary64-threshold-le-v1"]
    run_id: str = Field(min_length=1, max_length=64)
    dataset_version_id: str = Field(min_length=1, max_length=64)
    dataset_digest: Digest
    artifact_digests: dict[str, Digest] = Field(min_length=5, max_length=5)
    features: list[str] = Field(min_length=13, max_length=13)
    labels: list[int] = Field(min_length=3, max_length=3)
    range_partition: Literal["train"]
    training_ranges: list[TrainingRange] = Field(min_length=13, max_length=13)
    nodes: list[Annotated[Branch | Leaf, Field(discriminator="kind")]] = Field(
        min_length=1, max_length=15
    )


def _number(token: str, convert: type[int] | type[float]) -> int | float:
    if len(token) > 64:
        raise ValueError("Number token is too long")
    value = convert(token)
    if not math.isfinite(value):
        raise ValueError("Number must be finite")
    return value


def _check_tree(model: TreeExport) -> None:
    visited = set()

    def visit(index: int, depth: int) -> None:
        if depth > 3 or index >= len(model.nodes) or index in visited:
            raise InvalidInput("Invalid numerical tree topology.")
        visited.add(index)
        node = model.nodes[index]
        if isinstance(node, Branch):
            visit(node.left, depth + 1)
            visit(node.right, depth + 1)
        elif not math.isclose(
            math.fsum(node.probabilities), 1.0, rel_tol=0, abs_tol=ABS_PROBABILITY_TOLERANCE
        ):
            raise InvalidInput("Invalid numerical tree leaf probabilities.")

    visit(0, 0)
    if len(visited) != len(model.nodes):
        raise InvalidInput("Numerical tree contains unreachable nodes.")


def parse_export(raw: bytes) -> TreeExport:
    if len(raw) > MAX_EXPORT_BYTES:
        raise InvalidInput("Numerical export exceeds the 64 KiB limit.")
    try:
        text = raw.decode("utf-8")
        check_depth(text)
        data = json.loads(
            text,
            object_pairs_hook=unique_fields,
            parse_int=lambda token: _number(token, int),
            parse_float=lambda token: _number(token, float),
            parse_constant=lambda token: _number(token, float),
        )
        model = TreeExport.model_validate(data)
    except (ValueError, ValidationError, RecursionError) as error:
        raise InvalidInput("Invalid or unsupported numerical export.") from error
    if tuple(model.features) != FEATURES or tuple(model.labels) != LABELS:
        raise InvalidInput("Invalid Wine feature or class identity.")
    if any(bounds.min > bounds.max for bounds in model.training_ranges):
        raise InvalidInput("Invalid training range in numerical export.")
    _check_tree(model)
    return model


def _tree_input(value: float) -> float:
    if type(value) not in (float, int):
        raise InvalidInput("Features must be finite numbers.")
    try:
        rounded = struct.unpack("<f", struct.pack("<f", value))[0]
    except (OverflowError, struct.error) as error:
        raise InvalidInput("Feature exceeds finite binary32 input.") from error
    if not math.isfinite(rounded):
        raise InvalidInput("Feature exceeds finite binary32 input.")
    return rounded


@dataclass(frozen=True)
class NumericalPrediction:
    predicted_class: int
    probabilities: tuple[float, ...]


def evaluate(
    model: TreeExport, values: list[float], *, steps: list[dict] | None = None
) -> NumericalPrediction:
    """Evaluate a previously validated export in its declared feature order."""
    if len(values) != len(FEATURES):
        raise InvalidInput("The Wine tree requires exactly 13 features.")
    features = [_tree_input(value) for value in values]
    index = 0
    node = model.nodes[index]
    while isinstance(node, Branch):
        effective = features[node.feature]
        left = effective <= node.threshold
        child = node.left if left else node.right
        if steps is not None:
            steps.append(
                {
                    "node": index,
                    "feature": model.features[node.feature],
                    "effective_input": effective,
                    "threshold": node.threshold,
                    "branch": "left" if left else "right",
                    "child": child,
                }
            )
        index = child
        node = model.nodes[index]
    winner = max(range(len(model.labels)), key=node.probabilities.__getitem__)
    return NumericalPrediction(model.labels[winner], tuple(node.probabilities))


def require_parity(model: TreeExport, features, classes, probabilities) -> None:
    for vector, label, expected in zip(features, classes, probabilities, strict=True):
        result = evaluate(model, vector)
        if (
            result.predicted_class != label
            or len(expected) != len(model.labels)
            or any(
                not math.isclose(value, reference, rel_tol=0, abs_tol=ABS_PROBABILITY_TOLERANCE)
                for value, reference in zip(result.probabilities, expected, strict=True)
            )
        ):
            raise InvalidInput("Numerical export failed recorded prediction parity.")


def bound_digests(run: dict) -> dict[str, str]:
    source = "reproduce.py" if run.get("parent_run_id") else "train.py"
    entries = {item["name"]: item["digest"] for item in run["artifacts"]}
    names = (*_BINDINGS, source)
    if any(name not in entries for name in names):
        raise InvalidInput("Missing numerical export provenance.")
    return {name: entries[name] for name in names}


@dataclass(frozen=True)
class VerifiedModel:
    record: TreeExport
    digest: str
    evidence: PredictionEvidence | None = None
    validation_inputs: dict[int, dict[str, str]] = field(default_factory=dict)

    def decision_path(self, index: int) -> dict:
        values = self.validation_inputs.get(index)
        if values is None or self.evidence is None:
            raise NotFound("Row is outside the recorded validation evidence.")
        row = next(row for row in self.evidence.record.rows if row.row_index == index)
        steps: list[dict] = []
        computed = evaluate(self.record, [float(value) for value in values.values()], steps=steps)
        return {
            "recorded": self.evidence.item(row),
            "features": values,
            "steps": steps,
            "leaf": steps[-1]["child"] if steps else 0,
            "computed": {
                "output_kind": "classification",
                "predicted_class": computed.predicted_class,
                "probabilities": [
                    {"class": label, "value": value}
                    for label, value in zip(self.record.labels, computed.probabilities, strict=True)
                ],
            },
        }

    @property
    def reference(self) -> str:
        return f"mlw:run:{self.record.run_id}:sha256:{self.digest}:inference-model:v1"


def load_model(service: WorkspaceService, run: dict) -> VerifiedModel | None:
    """Read a completed run's bounded evidence and validate its numerical export."""
    from ml_workspace.reproduce import verify_source

    entries = {item["name"]: item for item in run["artifacts"]}
    if run["status"] != "COMPLETED" or EXPORT_NAME not in entries:
        return None
    entry = entries[EXPORT_NAME]
    if entry["size_bytes"] > MAX_EXPORT_BYTES:
        raise InvalidInput("Numerical export exceeds the 64 KiB limit.")
    record = parse_export(_verified_bytes(service, entry, MAX_EXPORT_BYTES))
    if (
        record.run_id != run["id"]
        or record.dataset_version_id != run["dataset_version_id"]
        or record.dataset_digest != run["dataset_version"]["digest"]
        or record.artifact_digests != bound_digests(run)
    ):
        raise InvalidInput("Numerical export disagrees with run evidence identity.")

    @cache
    def read(_run_id: str, name: str) -> bytes:
        return _verified_bytes(service, entries[name], MIB)

    source = source_for_evaluation(run)
    verify_source(source, read, run["id"])
    manifest = read_manifest(run, read)
    split = read_split(run, read)
    if (
        manifest.classifier != "DecisionTreeClassifier"
        or manifest.preprocessing != "passthrough"
        or manifest.preprocessing_parameters != {}
        or manifest.target != "cultivar"
        or manifest.seed != 42
        or run["parameters"] != {"model": "tree", "seed": 42}
        or record.features != manifest.features
        or record.labels != manifest.evaluation.labels
        or (len(split.train), len(split.validation), len(split.test)) != (106, 36, 36)
    ):
        raise InvalidInput("Numerical export disagrees with the supported Wine recipe.")

    data = _verified_bytes(service, run["dataset_version"], 8 * MIB)
    selected = set(split.train) | set(split.validation)
    vectors = {}
    validation_indices = set(split.validation)
    validation_inputs = {}

    def observe(index: int, row: list[str]) -> None:
        if index in selected:
            vector = [float(value) for value in row[:-1]]
            if not all(math.isfinite(value) for value in vector):
                raise InvalidInput("Invalid numeric features in the Wine snapshot.")
            vectors[index] = vector
            if index in validation_indices:
                validation_inputs[index] = dict(zip(record.features, row[:-1], strict=True))

    predictions = read_validation_predictions(
        run, read, data, max_classes=3, definition=(manifest, split), observe=observe
    )
    verify_snapshot_predictions(record, vectors, split.train, predictions.rows)
    parameters = manifest.parameters
    if (
        parameters != _QUALIFIED_PARAMETERS
        or any(
            type(parameters[key]) is not type(value) for key, value in _QUALIFIED_PARAMETERS.items()
        )
        or manifest.python != _QUALIFIED_PYTHON
        or manifest.platform != _QUALIFIED_PLATFORM
        or manifest.packages != _QUALIFIED_PACKAGES
    ):
        raise UnqualifiedTreeProfile("Wine tree training profile is outside qualification.")
    return VerifiedModel(
        record,
        entry["digest"],
        PredictionEvidence(predictions, data, entries[PREDICTIONS_ARTIFACT]["digest"]),
        validation_inputs,
    )


def verify_snapshot_predictions(record, vectors, training_indices, predictions) -> None:
    for bounds, observed in zip(
        record.training_ranges,
        zip(*(vectors[index] for index in training_indices), strict=True),
        strict=True,
    ):
        if (bounds.min, bounds.max) != (min(observed), max(observed)):
            raise InvalidInput("Numerical export training ranges disagree with the saved split.")
    if any(row.probabilities is None for row in predictions):
        raise InvalidInput("Numerical export requires recorded validation probabilities.")
    require_parity(
        record,
        (vectors[row.row_index] for row in predictions),
        (row.predicted for row in predictions),
        (row.probabilities for row in predictions),
    )
