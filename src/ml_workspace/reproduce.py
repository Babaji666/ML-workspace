"""Retrain the supported Wine recipe on the client from verified workspace inputs."""

import csv
import hashlib
import io
import json
import pickle
import platform
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from ml_workspace.comparison import METRICS, evidence
from ml_workspace.errors import InvalidInput
from ml_workspace.inference_export import log_tree_export
from ml_workspace.predictions import log_validation_predictions

# Only reviewed versions of the same Wine training protocol are eligible for a rerun.
WINE_TRAINING_SOURCES = {
    "959e28cd2c7f73692533b15e9e8a7a54f850cfd63e3c799c1d8dfa2e5ae8ae51",  # original
    "a1033cf46fedd833e518828bd5cfc87a229151b04be37c5c85e59ee763aaf094",  # with run logs
    "8ca26f435290797138e5e22a0891755f84023539573bab725dbf4516fb7a24e4",  # with predictions
    "2f3c8465cfa11814119456865d952215b863cf013e3356927f89ef0971fb06d2",  # tree export
}
PRE_LOGS_RERUN_SOURCE = "7efe006e10292bc0284c87f47651a42eef49b14d97ba6ed2e87f85be40526ebb"
RC4_RERUN_SOURCE = "ccf15df1ed49dcd1fbd7748208c81c9ccc8860e1385e16f9eea93dafbd8ff788"
RC6_RERUN_SOURCE = "2376ea15575d474cc788b8c2d9fa390f7561c76092c67dbb22b9a0bc77f6786d"
STAGE7_PREDICTIONS_RERUN_SOURCE = "6cdb60c74f37a8c8b8d1c04b735c55f99a5d74ee59e6861edb6939f51fb5ebf2"
ABS_TOLERANCE = 1e-9
PACKAGES = ("scikit-learn", "numpy", "scipy", "joblib", "threadpoolctl")


def source_digest(content: bytes) -> str:
    return hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()


def verify_source(source: dict, read, run_id: str) -> None:
    name = source["name"]
    if name == "train.py":
        allowed = WINE_TRAINING_SOURCES
    elif name == "reproduce.py":
        allowed = {
            PRE_LOGS_RERUN_SOURCE,
            RC4_RERUN_SOURCE,
            RC6_RERUN_SOURCE,
            STAGE7_PREDICTIONS_RERUN_SOURCE,
            source_digest(Path(__file__).read_bytes()),
        }
    else:
        raise InvalidInput("Training source differs from the supported Wine recipe.")
    if source["size_bytes"] > 1024 * 1024 or source_digest(read(run_id, name)) not in allowed:
        raise InvalidInput("Training source differs from the supported Wine recipe.")


def verify_runtime(manifest):
    actual = {
        "python": platform.python_version(),
        "packages": {name: version(name) for name in PACKAGES},
    }
    for key, value in actual.items():
        if getattr(manifest, key) != value:
            raise InvalidInput(
                f"Recorded {key} differs from this environment. "
                f"Expected {getattr(manifest, key)}. Found {value}."
            )


def rerun(client, run_id: str, *, operation_id: str | None = None) -> dict:
    parent = client.get_run(run_id)
    manifest, split, source = evidence(parent, client.artifact_bytes)
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import accuracy_score, f1_score
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.tree import DecisionTreeClassifier
    except ImportError as error:
        raise InvalidInput("Install the ml extra to rerun the Wine example.") from error

    verify_runtime(manifest)
    recipe_path = Path(__file__)
    verify_source(source, client.artifact_bytes, run_id)
    if manifest.classifier == "LogisticRegression":
        model = LogisticRegression(max_iter=1000, random_state=manifest.seed)
        preprocessing = StandardScaler()
        expected_preprocessing = "StandardScaler"
        preprocessing_parameters = preprocessing.get_params()
        name = "logistic"
    elif manifest.classifier == "DecisionTreeClassifier":
        model = DecisionTreeClassifier(max_depth=3, random_state=manifest.seed)
        preprocessing = "passthrough"
        expected_preprocessing = preprocessing
        preprocessing_parameters = {}
        name = "tree"
    else:
        raise InvalidInput("Unsupported Wine classifier.")
    if (
        model.get_params() != manifest.parameters
        or manifest.preprocessing != expected_preprocessing
        or manifest.preprocessing_parameters != preprocessing_parameters
        or parent["parameters"] != {"model": name, "seed": manifest.seed}
        or manifest.seed != 42
    ):
        raise InvalidInput("Recorded settings disagree with the supported Wine recipe.")

    data = client.dataset_bytes(manifest.dataset_version_id)
    if hashlib.sha256(data).hexdigest() != manifest.dataset_digest:
        raise InvalidInput("Downloaded CSV digest differs from the manifest.")
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig")))
    if next(rows, None) != [*manifest.features, manifest.target] or manifest.target != "cultivar":
        raise InvalidInput("CSV columns disagree with the Wine recipe.")
    try:
        matrix = np.asarray(list(rows), dtype=float)
    except ValueError as error:
        raise InvalidInput("Wine training requires numeric CSV rows.") from error
    if (
        matrix.shape != (178, 14)
        or len(split.train) + len(split.validation) + len(split.test) != len(matrix)
        or not np.isfinite(matrix).all()
    ):
        raise InvalidInput("Unexpected Wine matrix or incomplete split.")
    features, labels = matrix[:, :-1], matrix[:, -1]
    if any(
        np.unique(labels[indices]).tolist() != manifest.evaluation.labels
        for indices in (split.train, split.validation)
    ) or manifest.evaluation.labels != [0, 1, 2]:
        raise InvalidInput("Training or validation labels disagree with the Wine protocol.")

    with client.tracked_run(
        manifest.dataset_version_id,
        parent["experiment_name"],
        parent_run_id=run_id,
        rerun_operation_id=operation_id,
    ) as child:
        client.log_message(
            child, f"Repeating {manifest.classifier} on {len(split.train)} training rows."
        )
        pipeline = Pipeline([("preprocessing", preprocessing), ("classifier", model)])
        training_features = features[split.train]
        pipeline.fit(training_features, labels[split.train].astype(int))
        validation_features = features[split.validation]
        predicted = pipeline.predict(validation_features)
        probabilities = pipeline.predict_proba(validation_features)
        observed = labels[split.validation]
        metrics = {
            "validation_accuracy": accuracy_score(observed, predicted),
            "validation_f1_macro": f1_score(observed, predicted, average="macro"),
        }
        errors = {key: abs(metrics[key] - parent["metrics"][key]) for key in METRICS}
        report = {
            "parent_run_id": run_id,
            "run_id": child,
            "absolute_tolerance": ABS_TOLERANCE,
            "absolute_errors": errors,
            "matched": all(v <= ABS_TOLERANCE for v in errors.values()),
        }
        client.log_values(child, parameters=parent["parameters"], metrics=metrics)
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            for filename, contents in {
                "manifest.json": manifest.model_copy(
                    update={"platform": platform.platform()}
                ).model_dump(),
                "split.json": split.model_dump(),
                "reproduction.json": report,
            }.items():
                path = folder / filename
                path.write_text(json.dumps(contents, indent=2), encoding="utf-8")
                client.log_artifact(child, path)
            model_path = folder / "model.pkl"
            model_path.write_bytes(pickle.dumps(pipeline))
            client.log_artifact(child, model_path)
            client.log_artifact(child, recipe_path)
            log_validation_predictions(
                client,
                child,
                folder,
                data,
                observed.astype(int),
                predicted,
                probabilities,
            )
            if name == "tree":
                log_tree_export(
                    client,
                    child,
                    folder,
                    pipeline,
                    training_features,
                    validation_features,
                    predicted,
                    probabilities,
                )
    return report
