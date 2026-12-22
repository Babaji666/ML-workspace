"""Atomic Studio ownership and publication in the existing run schema."""

import hashlib
import io
import json
import math
from uuid import uuid4

from ml_workspace.errors import Conflict, InvalidInput, NotFound
from ml_workspace.llm_records import pending as language_execution_pending
from ml_workspace.prediction_explorer import class_statistics
from ml_workspace.service import STUDIO_KEY, timestamp
from ml_workspace.studio_recipes import EVIDENCE_NAME, MAX_EVIDENCE, RECIPES, partition, read_inputs
from ml_workspace.studio_training import encode

_CLAIM = """
SELECT r.id AS run_id, r.status, r.dataset_version_id, p.value_json
FROM runs r JOIN parameters p ON p.run_id = r.id AND p.name = ?
JOIN run_logs owner ON owner.run_id = r.id AND owner.event_id = 'studio.claim'
"""


def get_job(service, operation):
    with service.database.connect(read_only=True) as db:
        row = db.execute(_CLAIM + " WHERE r.id = ?", (STUDIO_KEY, operation.hex)).fetchone()
    if row is None:
        raise NotFound("Training job not found.")
    return dict(row)


def claim(service, operation, config):
    job_id = operation.hex
    claimed = encode(encode(config).decode()).decode()
    with service.database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute(_CLAIM + " WHERE r.id = ?", (STUDIO_KEY, job_id)).fetchone()
        if prior is not None:
            if prior["value_json"] != claimed:
                raise Conflict("Operation ID already belongs to a different configuration.")
            return False
        if db.execute("SELECT 1 FROM runs WHERE id = ?", (job_id,)).fetchone():
            raise Conflict("Operation ID already identifies a run.")
        if db.execute(_CLAIM + " WHERE r.status = 'RUNNING' LIMIT 1", (STUDIO_KEY,)).fetchone():
            raise Conflict("Training Studio is busy. Retry after the active job exits.")
        if language_execution_pending(db):
            raise Conflict("Language generation is active or its termination is unconfirmed.")
        experiment = config["experiment"]
        db.execute("INSERT OR IGNORE INTO experiments VALUES (?, ?)", (uuid4().hex, experiment))
        entry = db.execute("SELECT id FROM experiments WHERE name = ?", (experiment,)).fetchone()
        db.execute(
            "INSERT INTO runs (id, experiment_id, dataset_version_id, status, started_at) "
            "VALUES (?, ?, ?, 'RUNNING', ?)",
            (job_id, entry["id"], config["dataset_version_id"], timestamp()),
        )
        db.execute(
            "INSERT INTO run_logs(run_id,event_id,recorded_at,level,message) VALUES "
            "(?, 'studio.claim', ?, 'INFO', 'Training Studio accepted the job.')",
            (job_id, timestamp()),
        )
        db.executemany(
            "INSERT INTO parameters VALUES (?, ?, ?)",
            [(job_id, STUDIO_KEY, claimed), (job_id, "model", json.dumps(config["recipe"]))],
        )
    return True


def record_event(service, run_id, phase, message):
    with service.database.connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO run_logs(run_id,event_id,recorded_at,level,message) "
            "VALUES (?, ?, ?, 'INFO', ?)",
            (run_id, "studio." + phase, timestamp(), message),
        )


def failures_to_recover(service):
    with service.database.connect(read_only=True) as db:
        return [
            row["run_id"]
            for row in db.execute(_CLAIM + " WHERE r.status = 'RUNNING'", (STUDIO_KEY,))
        ]


def fail(service, run_id, reason, message):
    with service.database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        updated = db.execute(
            "UPDATE runs SET status='FAILED', ended_at=? WHERE id=? AND status='RUNNING' "
            "AND EXISTS (SELECT 1 FROM run_logs WHERE run_id=? AND event_id='studio.claim')",
            (timestamp(), run_id, run_id),
        )
        if updated.rowcount:
            db.execute(
                "INSERT INTO run_logs(run_id,event_id,recorded_at,level,message) VALUES "
                "(?, ?, ?, 'ERROR', ?)",
                (run_id, "studio." + reason, timestamp(), message[:500]),
            )


def validation_protocol(raw, config, evidence):
    # Reconcile the installed worker's results independently before any publication.
    if (
        evidence.get("schema_version") != 1
        or evidence.get("task") != "classification"
        or evidence.get("recipe_revision") != 1
        or evidence.get("preprocessing") != RECIPES[config["recipe"]]["preprocessing"]
    ):
        raise InvalidInput("Training evidence uses an unexpected recipe contract.")
    _, labels = read_inputs(raw, config)
    expected = partition(labels, config["seed"])
    classes = sorted(set(labels))
    if any(
        evidence[key] != config[key]
        for key in ("recipe", "target", "features", "seed", "parameters")
    ):
        raise InvalidInput("Training configuration disagrees with worker evidence.")
    if evidence["split"] != expected or evidence["classes"] != classes:
        raise InvalidInput("Training partition or labels disagree with worker evidence.")
    return labels, expected, classes


def validate_evidence(raw, config, evidence):
    if config["recipe"] == "kmeans":
        from ml_workspace.studio_clusters import validate

        return validate(raw, config, evidence)
    if config["recipe"] == "ridge":
        from ml_workspace.studio_regression import validate

        return validate(raw, config, evidence)
    labels, expected, classes = validation_protocol(raw, config, evidence)
    if [row["index"] for row in evidence["predictions"]] != expected["validation"]:
        raise InvalidInput("The fitted evidence must contain the exact validation rows.")
    indices = {label: index for index, label in enumerate(classes)}
    matrix = [[0] * len(classes) for _ in classes]
    for row in evidence["predictions"]:
        probabilities = row["probabilities"]
        if (
            row["observed"] != labels[row["index"]]
            or row["predicted"] not in indices
            or len(probabilities) != len(classes)
            or any(not math.isfinite(value) or not 0 <= value <= 1 for value in probabilities)
            or not math.isclose(math.fsum(probabilities), 1.0, rel_tol=0, abs_tol=1e-12)
        ):
            raise InvalidInput("Validation prediction evidence is inconsistent.")
        matrix[indices[row["observed"]]][indices[row["predicted"]]] += 1
    metrics = {
        "validation_accuracy": sum(matrix[i][i] for i in range(len(classes)))
        / len(expected["validation"]),
        "validation_f1_macro": math.fsum(
            item["f1"] or 0.0 for item in class_statistics(list(range(len(classes))), matrix)
        )
        / len(classes),
    }
    if evidence["metrics"].keys() != metrics.keys() or any(
        not math.isclose(evidence["metrics"][key], value, rel_tol=0, abs_tol=1e-12)
        for key, value in metrics.items()
    ):
        raise InvalidInput("Recorded metrics do not reconcile with validation predictions.")

    validate_history(config, evidence, metrics)


def validate_history(config, evidence, metrics):
    history = evidence.get("history")
    if config["recipe"] == "sgd":
        epochs = config["parameters"]["epochs"]
        if (
            not history
            or history["version"] != 1
            or history["step_label"] != "Epoch"
            or history["steps"] != list(range(1, epochs + 1))
            or [item["name"] for item in history["metrics"]] != ["Accuracy", "Log loss"]
        ):
            raise InvalidInput("SGD history must contain one observation per completed epoch.")
        for metric, unit in zip(history["metrics"], ("fraction", "number"), strict=True):
            if metric["unit"] != unit or [s["name"] for s in metric["series"]] != [
                "Training",
                "Validation",
            ]:
                raise InvalidInput("SGD history series are invalid.")
            for series in metric["series"]:
                if len(series["values"]) != epochs or any(
                    not math.isfinite(value) or value < 0 or (unit == "fraction" and value > 1)
                    for value in series["values"]
                ):
                    raise InvalidInput("SGD history contains invalid observations.")
        if not math.isclose(
            history["metrics"][0]["series"][1]["values"][-1],
            metrics["validation_accuracy"],
            rel_tol=0,
            abs_tol=1e-12,
        ):
            raise InvalidInput("Final SGD epoch disagrees with validation accuracy.")
    elif history is not None:
        raise InvalidInput("This recipe does not record epoch histories.")


def publish(service, run_id, digest, evidence, binary, *, export=None):
    binary_digest = hashlib.sha256(binary).hexdigest()
    evidence = {
        **evidence,
        "run_id": run_id,
        "dataset_digest": digest,
        "model_digest": binary_digest,
    }
    encoded = encode(evidence)
    if len(encoded) > MAX_EVIDENCE or not binary:
        raise InvalidInput("Fitted output exceeds the publication contract.")
    pending = [
        ("model.pkl", binary),
        (EVIDENCE_NAME, encoded),
    ]
    if export is not None:
        from ml_workspace.studio_inference import NAME, binding

        record = encode({**binding(evidence, hashlib.sha256(encoded).hexdigest()), "state": export})
        if len(record) > MAX_EVIDENCE:
            raise InvalidInput("Numerical export exceeds Studio limits.")
        pending.append((NAME, record))
    if evidence.get("history"):
        pending.append(("metric-history.json", encode(evidence["history"])))
    registered = [(name, *service.store.put(io.BytesIO(data))) for name, data in pending]
    with service.database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        job = db.execute(_CLAIM + " WHERE r.id=?", (STUDIO_KEY, run_id)).fetchone()
        if job is None or job["status"] != "RUNNING":
            raise Conflict("Training job no longer owns a running reservation.")
        for name, artifact_digest, size in registered:
            db.execute("INSERT OR IGNORE INTO blobs VALUES (?, ?)", (artifact_digest, size))
            db.execute("INSERT INTO artifacts VALUES (?, ?, ?)", (run_id, name, artifact_digest))
        db.executemany(
            "INSERT INTO metrics VALUES (?, ?, ?)",
            [
                (run_id, name, value)
                for name, value in evidence["metrics"].items()
                if value is not None
            ],
        )
        db.execute(
            "UPDATE runs SET status='COMPLETED', ended_at=? WHERE id=?", (timestamp(), run_id)
        )
