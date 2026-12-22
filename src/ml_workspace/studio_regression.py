"""Numeric validation evidence. No estimator imports in the API process."""

import json
import math
import random

from ml_workspace.errors import InvalidInput
from ml_workspace.studio_recipes import REGRESSION_RECIPES, read_inputs


def split_rows(count, seed):
    rows = list(range(count))
    random.Random(seed).shuffle(rows)
    fifth = count // 5
    return {
        "train": sorted(rows[2 * fifth :]),
        "validation": sorted(rows[fifth : 2 * fifth]),
        "test": sorted(rows[:fifth]),
    }


def scores(actual, errors):
    n = len(actual)
    mean = math.fsum(actual) / n
    total = math.fsum((y - mean) ** 2 for y in actual)
    squared = math.fsum(e**2 for e in errors)
    if total == 0 and min(actual) != max(actual):
        raise InvalidInput("Target variance below numeric precision.")
    result = {
        "validation_mae": math.fsum(map(abs, errors)) / n,
        "validation_rmse": math.sqrt(squared / n),
        "validation_r2": None if min(actual) == max(actual) else 1 - squared / total,
    }
    if any(v is not None and not math.isfinite(v) for v in result.values()):
        raise InvalidInput("Non-finite regression metrics.")
    return result


def evaluation(config, y, predicted, environment):
    split = split_rows(len(y), config["seed"])
    train = split["train"]
    mean = math.fsum(y[i] for i in train) / len(train)
    rows = [
        dict(index=i, observed=y[i], predicted=p, residual=y[i] - p)
        for i, p in zip(split["validation"], predicted, strict=True)
    ]
    actual = [r["observed"] for r in rows]
    return {
        **{k: config[k] for k in ("recipe", "features", "target", "seed", "parameters")},
        "schema_version": 1,
        "task": "regression",
        "recipe_revision": 1,
        "preprocessing": REGRESSION_RECIPES[config["recipe"]]["preprocessing"],
        "split": split,
        "environment": environment,
        "predictions": rows,
        "metrics": scores(actual, [r["residual"] for r in rows]),
        "baseline": {"mean": mean, "metrics": scores(actual, [a - mean for a in actual])},
    }


def validate(raw, config, doc):
    matrix, y = read_inputs(raw, config)
    try:
        env = doc["environment"]
        if set(env) != {
            "python",
            "platform",
            "numpy",
            "scikit-learn",
            "ml-workspace-local",
        } or not all(isinstance(v, str) and v for v in env.values()):
            raise InvalidInput("Invalid regression environment.")
        predicted = [r["predicted"] for r in doc["predictions"]]
        if any(type(p) is not float or not math.isfinite(p) for p in predicted):
            raise InvalidInput("Invalid regression prediction.")
        expected = evaluation(config, y, predicted, env)
        # Strict canonical comparison also rejects boolean indices and extra fields.
        if json.dumps(doc, sort_keys=True, allow_nan=False) != json.dumps(
            expected, sort_keys=True, allow_nan=False
        ):
            raise InvalidInput("Regression evidence disagrees with the snapshot or recipe.")
        return matrix
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise InvalidInput("Invalid regression evidence.") from exc
