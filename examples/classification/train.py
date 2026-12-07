"""Track two CPU classifiers using one immutable Wine CSV snapshot."""

import argparse
import csv
import io
import json
import pickle
import platform
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.datasets import load_wine
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from ml_workspace import Client
from ml_workspace.inference_export import log_tree_export
from ml_workspace.predictions import log_validation_predictions

SEED = 42


def register_wine(client, folder):
    wine = load_wine()
    source = folder / "wine.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([*wine.feature_names, "cultivar"])
        for features, target in zip(wine.data, wine.target, strict=True):
            writer.writerow([*features, int(target)])
    return client.ingest_csv(source, "wine")


def train(client, folder):
    dataset = register_wine(client, folder)
    data = client.dataset_bytes(dataset["id"])
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig")))
    columns = next(rows)
    matrix = np.asarray(list(rows), dtype=float)
    features, labels = matrix[:, :-1], matrix[:, -1].astype(int)
    development, test = train_test_split(
        np.arange(len(labels)), test_size=0.2, stratify=labels, random_state=SEED
    )
    training, validation = train_test_split(
        development, test_size=0.25, stratify=labels[development], random_state=SEED
    )
    split = {
        "dataset_digest": dataset["digest"],
        "index_base": 0,
        "train": training.tolist(),
        "validation": validation.tolist(),
        "test": test.tolist(),
    }
    (folder / "split.json").write_text(json.dumps(split), encoding="utf-8")
    estimators = [
        ("logistic", StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED)),
        ("tree", "passthrough", DecisionTreeClassifier(max_depth=3, random_state=SEED)),
    ]
    print(
        f"Dataset has {len(labels)} rows. Train {len(training)}, validation {len(validation)}, "
        f"held-out test {len(test)}."
    )
    for name, preprocessing, estimator in estimators:
        with client.tracked_run(dataset["id"], "wine-classification") as run_id:
            client.log_message(
                run_id, f"Fitting {type(estimator).__name__} on {len(training)} rows."
            )
            pipeline = Pipeline([("preprocessing", preprocessing), ("classifier", estimator)])
            training_features = features[training]
            pipeline.fit(training_features, labels[training])
            validation_features = features[validation]
            observed = labels[validation]
            predicted = pipeline.predict(validation_features)
            probabilities = pipeline.predict_proba(validation_features)
            metrics = {
                "validation_accuracy": accuracy_score(observed, predicted),
                "validation_f1_macro": f1_score(observed, predicted, average="macro"),
            }
            manifest = {
                "dataset_version_id": dataset["id"],
                "dataset_digest": dataset["digest"],
                "features": columns[:-1],
                "target": columns[-1],
                "seed": SEED,
                "evaluation": {
                    "split": "validation",
                    "labels": pipeline.classes_.tolist(),
                    "f1_average": "macro",
                },
                "classifier": type(estimator).__name__,
                "parameters": estimator.get_params(),
                "preprocessing": "StandardScaler" if name == "logistic" else "passthrough",
                "preprocessing_parameters": preprocessing.get_params()
                if name == "logistic"
                else {},
                "python": platform.python_version(),
                "platform": platform.platform(),
                "packages": {
                    pkg: version(pkg)
                    for pkg in ("scikit-learn", "numpy", "scipy", "joblib", "threadpoolctl")
                },
            }
            (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            with (folder / "model.pkl").open("wb") as handle:
                pickle.dump(pipeline, handle)
            client.log_values(run_id, parameters={"model": name, "seed": SEED}, metrics=metrics)
            for path in (
                folder / "manifest.json",
                folder / "split.json",
                folder / "model.pkl",
                Path(__file__),
            ):
                client.log_artifact(run_id, path)
            log_validation_predictions(
                client,
                run_id,
                folder,
                data,
                observed,
                predicted,
                probabilities,
            )
            if name == "tree":
                log_tree_export(
                    client,
                    run_id,
                    folder,
                    pipeline,
                    training_features,
                    validation_features,
                    predicted,
                    probabilities,
                )
        print(f"{name}: validation macro-F1 {metrics['validation_f1_macro']:.3f}, run {run_id}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    with TemporaryDirectory() as directory, Client(parser.parse_args().url) as client:
        train(client, Path(directory))
