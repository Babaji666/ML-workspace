"""Installed Studio worker. The parent sends only validated configuration and CSV bytes."""

import json
import os
import pickle
import platform
import sys
from importlib.metadata import version
from multiprocessing.shared_memory import SharedMemory

from ml_workspace.errors import InvalidInput
from ml_workspace.studio_recipes import (
    MAX_DATA,
    MAX_EVIDENCE,
    MAX_MODEL,
    RECIPES,
    partition,
    read_inputs,
)


def encode(payload):
    return json.dumps(payload, allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode()


def environment():
    return {
        "python": platform.python_version(),
        "platform": sys.platform,
        **{key: version(key) for key in ("numpy", "scikit-learn", "ml-workspace-local")},
    }


def fit(raw, config, report, *, export=None):
    import numpy as np
    from sklearn.linear_model import LogisticRegression, SGDClassifier
    from sklearn.metrics import accuracy_score, f1_score, log_loss
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier
    from threadpoolctl import threadpool_limits

    from ml_workspace.studio_inference import extract

    matrix, labels = read_inputs(raw, config)
    if config["recipe"] == "kmeans":
        from ml_workspace.studio_clusters import train

        with threadpool_limits(limits=1):
            doc, model = train(matrix, config, report, environment())
        if export is not None:
            export.update(doc["state"])
        return doc, pickle.dumps(model, protocol=5)
    if config["recipe"] == "ridge":
        from sklearn.linear_model import Ridge

        from ml_workspace.studio_regression import evaluation, split_rows

        split = split_rows(len(labels), config["seed"])
        report({"phase": "fitting", "counts": {k: len(v) for k, v in split.items()}})
        x = np.asarray(matrix, dtype=np.float64)
        train = split["train"]
        with threadpool_limits(limits=1):
            model = Pipeline(
                [
                    ("scale", StandardScaler()),
                    ("ridge", Ridge(solver="svd", **config["parameters"])),
                ]
            )
            model.fit(x[train], np.asarray(labels)[train])
            report({"phase": "evaluating"})
            predicted = model.predict(x[split["validation"]]).tolist()
        if export is not None:
            export.update(extract(model, "ridge"))
        return evaluation(config, labels, predicted, environment()), pickle.dumps(model, protocol=5)
    classes = sorted(set(labels))
    identities = {label: index for index, label in enumerate(classes)}
    split = partition(labels, config["seed"])
    x = np.asarray(matrix, dtype=np.float64)
    y = np.asarray([identities[label] for label in labels])
    train, validation = split["train"], split["validation"]
    recipe = config["recipe"]
    report({"phase": "fitting", "counts": {name: len(rows) for name, rows in split.items()}})
    history = None
    with threadpool_limits(limits=1):
        if recipe == "sgd":
            scaler = StandardScaler().fit(x[train])
            train_x, valid_x = scaler.transform(x[train]), scaler.transform(x[validation])
            estimator = SGDClassifier(loss="log_loss", random_state=config["seed"])
            order = np.random.default_rng(config["seed"])
            history = {
                "version": 1,
                "step_label": "Epoch",
                "steps": [],
                "metrics": [
                    {
                        "name": name,
                        "unit": unit,
                        "series": [
                            {"name": part, "values": []} for part in ("Training", "Validation")
                        ],
                    }
                    for name, unit in (("Accuracy", "fraction"), ("Log loss", "number"))
                ],
            }
            for epoch in range(1, config["parameters"]["epochs"] + 1):
                permutation = order.permutation(len(train))
                estimator.partial_fit(
                    train_x[permutation], y[train][permutation], classes=np.arange(len(classes))
                )
                history["steps"].append(epoch)
                observed = {"phase": "epoch", "epoch": epoch}
                for part, data, targets, series in (
                    ("training", train_x, y[train], 0),
                    ("validation", valid_x, y[validation], 1),
                ):
                    accuracy = float(accuracy_score(targets, estimator.predict(data)))
                    loss = float(
                        log_loss(
                            targets, estimator.predict_proba(data), labels=np.arange(len(classes))
                        )
                    )
                    history["metrics"][0]["series"][series]["values"].append(accuracy)
                    history["metrics"][1]["series"][series]["values"].append(loss)
                    observed[part + "_accuracy"] = accuracy
                    observed[part + "_loss"] = loss
                report(observed)
            model = Pipeline([("scale", scaler), ("classifier", estimator)])
        else:
            estimator = (
                DecisionTreeClassifier(random_state=config["seed"], **config["parameters"])
                if recipe == "decision-tree"
                else LogisticRegression(random_state=config["seed"], **config["parameters"])
            )
            scaler = "passthrough" if recipe == "decision-tree" else StandardScaler()
            model = Pipeline([("scale", scaler), ("classifier", estimator)])
            model.fit(x[train], y[train])
        report({"phase": "evaluating"})
        probabilities = model.predict_proba(x[validation]).tolist()
        predictions = model.predict(x[validation]).tolist()
        metrics = {
            "validation_accuracy": float(accuracy_score(y[validation], predictions)),
            "validation_f1_macro": float(
                f1_score(
                    y[validation],
                    predictions,
                    labels=list(range(len(classes))),
                    average="macro",
                    zero_division=0,
                )
            ),
        }
    evidence = {
        "schema_version": 1,
        "task": "classification",
        "recipe": recipe,
        "recipe_revision": 1,
        "preprocessing": RECIPES[recipe]["preprocessing"],
        "features": config["features"],
        "target": config["target"],
        "seed": config["seed"],
        "parameters": config["parameters"],
        "classes": classes,
        "split": split,
        "metrics": metrics,
        "predictions": [
            {
                "index": index,
                "observed": labels[index],
                "predicted": classes[predicted],
                "probabilities": probability,
            }
            for index, predicted, probability in zip(
                validation, predictions, probabilities, strict=True
            )
        ],
        "environment": environment(),
    }
    if history is not None:
        evidence["history"] = history
    if export is not None and recipe == "decision-tree":
        export.update(extract(model, recipe))
    return evidence, pickle.dumps(model, protocol=5)


def worker(connection, ready, buffer_name, size, config):
    def report(value):
        connection.send_bytes(encode(value))

    with connection:
        try:
            # The parent sends work only after assigning the Windows Job Object.
            if not ready.wait(10) or not 0 < size <= MAX_DATA:
                return
            with_memory = SharedMemory(name=buffer_name)
            try:
                raw = bytes(with_memory.buf[:size])
            finally:
                with_memory.close()
            for name in (
                "OMP_NUM_THREADS",
                "MKL_NUM_THREADS",
                "OPENBLAS_NUM_THREADS",
                "BLIS_NUM_THREADS",
                "NUMEXPR_NUM_THREADS",
            ):
                os.environ[name] = "1"
            export = {}
            evidence, model = fit(raw, config, report, export=export)
            if export:
                evidence["_numeric"] = export
            encoded = encode(evidence)
            if len(encoded) > MAX_EVIDENCE or len(model) > MAX_MODEL:
                raise InvalidInput("Training output exceeds the Studio evidence or model budget.")
            report({"phase": "ready"})
            connection.send_bytes(encoded)
            connection.send_bytes(model)
        except (InvalidInput, ValueError, OverflowError) as error:
            report({"phase": "error", "detail": str(error)[:500]})
        except EOFError:
            return
