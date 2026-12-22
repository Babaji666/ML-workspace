"""Bounded, versioned configuration and evidence for installed Studio recipes."""

import csv
import io
import math
from collections import Counter
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from ml_workspace.errors import InvalidInput

MAX_DATA = 8 * 1024 * 1024
MAX_ROWS = 10_000
MAX_COLUMNS = 256
MAX_FEATURES = 64
MAX_CLASSES = 8
MAX_MODEL = 4 * 1024 * 1024
MAX_EVIDENCE = 2 * 1024 * 1024
MAX_CONTROL = 16 * 1024
MEMORY = 512 * 1024 * 1024
DEADLINE = 120
EVIDENCE_NAME = "studio-evaluation.v1.json"

RECIPES = {
    "decision-tree": {
        "label": "Decision tree",
        "preprocessing": "passthrough",
        "history": False,
        "parameters": {"max_depth": {"label": "Maximum depth", "default": 5, "min": 1, "max": 12}},
    },
    "logistic": {
        "label": "Logistic regression",
        "preprocessing": "standard scaling",
        "history": False,
        "parameters": {
            "max_iter": {"label": "Maximum iterations", "default": 100, "min": 10, "max": 300}
        },
    },
}

RECIPES["sgd"] = {
    "label": "SGD classifier (log loss)",
    "preprocessing": "standard scaling",
    "history": True,
    "parameters": {"epochs": {"label": "Epochs", "default": 30, "min": 1, "max": 100}},
}

REGRESSION_RECIPES = {
    "ridge": {
        "label": "Ridge regression",
        "preprocessing": "standard scaling",
        "history": False,
        "parameters": {
            "alpha": {
                "label": "Regularization (alpha)",
                "min": 0.0001,
                "max": 10000,
                "default": 1.0,
            }
        },
    }
}

CLUSTERS = {
    "kmeans": {
        "label": "K-Means",
        "preprocessing": "standard scaling",
        "history": False,
        "parameters": {"n_clusters": {"label": "Clusters (k)", "min": 2, "max": 20, "default": 3}},
    }
}

Column = Annotated[str, Field(min_length=1, max_length=256)]
Key = Annotated[str, Field(min_length=1, max_length=64)]


class StudioConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    dataset_version_id: Key
    experiment: Annotated[str, Field(min_length=1, max_length=200, pattern=r"\S")]
    recipe: Key
    target: Column | None = None
    features: list[Column] = Field(min_length=1, max_length=MAX_FEATURES)
    seed: int = Field(ge=0, le=2**32 - 1, strict=True)
    parameters: dict[Key, StrictInt | StrictFloat] = Field(default_factory=dict, max_length=8)

    def resolved(self) -> dict:
        recipe = (
            RECIPES.get(self.recipe)
            or REGRESSION_RECIPES.get(self.recipe)
            or CLUSTERS.get(self.recipe)
        )
        if (self.target is None) != (self.recipe in CLUSTERS):
            raise InvalidInput("Only clustering omits the target.")
        if recipe is None:
            raise InvalidInput("Choose a supported training recipe.")
        fields = recipe["parameters"]
        if self.parameters.keys() - fields.keys():
            raise InvalidInput("Unknown hyperparameter for this recipe.")
        values = {}
        for name, rule in fields.items():
            value = self.parameters.get(name, rule["default"])
            if self.recipe not in REGRESSION_RECIPES and type(value) is not int:
                raise InvalidInput("Discrete parameters must be integers.")
            if not rule["min"] <= value <= rule["max"]:
                raise InvalidInput(f"{name} is outside the supported range.")
            values[name] = float(value) if self.recipe in REGRESSION_RECIPES else value
        if self.target in self.features or len(set(self.features)) != len(self.features):
            raise InvalidInput("Select unique features and keep the target separate.")
        return {**self.model_dump(mode="json"), "parameters": values}


def csv_rows(raw):
    if len(raw) > MAX_DATA:
        raise InvalidInput("Studio snapshots are limited to 8 MiB.")
    return csv.reader(
        io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""), strict=True
    )


def header(reader):
    columns = next(reader, [])
    if not 1 <= len(columns) <= MAX_COLUMNS or len(set(columns)) != len(columns):
        raise InvalidInput("Studio requires unique headers and at most 256 columns.")
    if any(not name.strip() or len(name) > 256 for name in columns):
        raise InvalidInput("Studio requires nonblank column names of at most 256 characters.")
    return columns


def read_inputs(raw, config):
    reader = csv_rows(raw)
    columns = header(reader)
    cluster = config.get("recipe") in CLUSTERS
    if (not cluster and config["target"] not in columns) or any(
        name not in columns for name in config["features"]
    ):
        raise InvalidInput("The target or a selected feature is absent from the snapshot.")
    target = None if cluster else columns.index(config["target"])
    features = [columns.index(name) for name in config["features"]]
    matrix, labels = [], []
    for index, row in enumerate(reader, 1):
        if index > MAX_ROWS or len(row) != len(columns):
            raise InvalidInput("Studio requires rectangular CSV data with at most 10,000 rows.")
        label = None if cluster else row[target]
        if config.get("recipe") in REGRESSION_RECIPES:
            try:
                label = float(label)
            except ValueError as exc:
                raise InvalidInput(
                    f"Regression target must be numeric on data row {index}."
                ) from exc
            if not math.isfinite(label):
                raise InvalidInput(f"Regression target must be finite on data row {index}.")
        elif not cluster and (not label.strip() or len(label) > 128):
            raise InvalidInput(f"Invalid classification label on data row {index}.")
        values = []
        for column in features:
            try:
                value = float(row[column])
            except ValueError as error:
                raise InvalidInput(
                    f"Feature {columns[column]!r} must be numeric on data row {index}."
                ) from error
            if not math.isfinite(value):
                raise InvalidInput(
                    f"Feature {columns[column]!r} must be finite on data row {index}."
                )
            values.append(value)
        matrix.append(values)
        labels.append(label)
    if config.get("recipe") in REGRESSION_RECIPES:
        if len(labels) < 20:
            raise InvalidInput("Regression requires at least 20 rows.")
        return matrix, labels
    if cluster:
        if len(matrix) < 20:
            raise InvalidInput("Clustering requires at least 20 rows.")
        return matrix, []
    counts = Counter(labels)
    if not 2 <= len(counts) <= MAX_CLASSES or min(counts.values()) < 10:
        raise InvalidInput("Studio requires 2–8 classes and at least ten rows in every class.")
    return matrix, labels


def partition(labels, seed):
    # Apportion each class independently, then order rows by source index.
    # This establishes exact membership and keeps every label in each partition.
    import random

    groups = {}
    for index, label in enumerate(labels):
        groups.setdefault(label, []).append(index)
    rng = random.Random(seed)
    split = {"train": [], "validation": [], "test": []}
    for label in sorted(groups):
        rows = groups[label]
        rng.shuffle(rows)
        fifth = (len(rows) + 2) // 5
        split["train"].extend(rows[2 * fifth :])
        split["validation"].extend(rows[fifth : 2 * fifth])
        split["test"].extend(rows[:fifth])
    return {name: sorted(indices) for name, indices in split.items()}
