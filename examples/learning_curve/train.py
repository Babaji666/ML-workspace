"""Record measured training and validation curves for a small offline Iris classifier."""

import argparse
import io
import json
import pickle
import platform
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.datasets import load_iris
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import accuracy_score, f1_score, log_loss
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml_workspace import Client

SEED = 42
EPOCHS = 20


def train(client: Client, folder: Path) -> str:
    iris = load_iris()
    csv_path = folder / "iris.csv"
    np.savetxt(
        csv_path,
        np.column_stack((iris.data, iris.target)),
        delimiter=",",
        header=",".join([*iris.feature_names, "species"]),
        comments="",
        fmt=["%.17g"] * len(iris.feature_names) + ["%d"],
    )
    dataset = client.ingest_csv(csv_path, "iris")
    snapshot = np.loadtxt(
        io.BytesIO(client.dataset_bytes(dataset["id"])), delimiter=",", skiprows=1
    )
    features, target = snapshot[:, :-1], snapshot[:, -1].astype(int)
    development, test = train_test_split(
        np.arange(len(target)), stratify=target, test_size=0.2, random_state=SEED
    )
    training, validation = train_test_split(
        development, stratify=target[development], test_size=0.25, random_state=SEED
    )
    with client.tracked_run(dataset["id"], "iris-learning-curve") as run:
        client.log_message(run, f"Starting {EPOCHS} epochs on {len(training)} training rows.")
        scaler = StandardScaler().fit(features[training])
        classifier = SGDClassifier(
            loss="log_loss", learning_rate="constant", eta0=0.02, shuffle=False, random_state=SEED
        )
        x_train, x_valid = (
            scaler.transform(features[training]),
            scaler.transform(features[validation]),
        )
        classes = np.unique(target[training])
        rng = np.random.default_rng(SEED)
        loss = {"Training": [], "Validation": []}
        accuracy = {"Training": [], "Validation": []}
        for _ in range(EPOCHS):
            order = rng.permutation(len(training))
            classifier.partial_fit(x_train[order], target[training][order], classes=classes)
            for name, x, y in (
                ("Training", x_train, target[training]),
                ("Validation", x_valid, target[validation]),
            ):
                loss[name].append(float(log_loss(y, classifier.predict_proba(x), labels=classes)))
                accuracy[name].append(float(accuracy_score(y, classifier.predict(x))))

        history = {
            "version": 1,
            "step_label": "Epoch",
            "steps": list(range(1, EPOCHS + 1)),
            "metrics": [
                {
                    "name": name,
                    "unit": unit,
                    "series": [{"name": key, "values": values} for key, values in series.items()],
                }
                for name, unit, series in (
                    ("Log loss", "number", loss),
                    ("Accuracy", "fraction", accuracy),
                )
            ],
        }
        pipeline = Pipeline([("preprocessing", scaler), ("classifier", classifier)])
        manifest = {
            "dataset_version_id": dataset["id"],
            "dataset_digest": dataset["digest"],
            "features": iris.feature_names,
            "target": "species",
            "seed": SEED,
            "evaluation": {
                "split": "validation",
                "labels": classes.tolist(),
                "f1_average": "macro",
            },
            "classifier": type(classifier).__name__,
            "parameters": {**classifier.get_params(), "epochs": EPOCHS},
            "preprocessing": "StandardScaler",
            "preprocessing_parameters": scaler.get_params(),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {
                pkg: version(pkg)
                for pkg in ("scikit-learn", "numpy", "scipy", "joblib", "threadpoolctl")
            },
        }
        split = {
            "dataset_digest": dataset["digest"],
            "index_base": 0,
            "train": training.tolist(),
            "validation": validation.tolist(),
            "test": test.tolist(),
        }
        client.log_values(
            run,
            parameters={"model": "SGDClassifier", "seed": SEED, "epochs": EPOCHS},
            metrics={
                "validation_accuracy": accuracy["Validation"][-1],
                "validation_f1_macro": float(
                    f1_score(
                        target[validation], pipeline.predict(features[validation]), average="macro"
                    )
                ),
            },
        )
        for name, record in (
            ("manifest.json", manifest),
            ("split.json", split),
            ("metric-history.json", history),
        ):
            path = folder / name
            path.write_text(json.dumps(record, allow_nan=False), encoding="utf-8")
            client.log_artifact(run, path)
        model_path = folder / "model.pkl"
        with model_path.open("wb") as handle:
            pickle.dump(pipeline, handle)
        client.log_artifact(run, model_path)
        client.log_artifact(run, Path(__file__))
        client.log_message(run, "Saved the fitted pipeline and measured training history.")
    return run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    url = parser.parse_args().url.rstrip("/")
    with TemporaryDirectory() as directory, Client(url) as client:
        run_id = train(client, Path(directory))
    print(f"Training history: {url}/#/runs/{run_id}?tab=charts")
