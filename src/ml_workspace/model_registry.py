"""Read-side projection of fitted artifacts and independently verified capabilities."""

from ml_workspace.discovery import search_pattern
from ml_workspace.errors import IntegrityFailure, InvalidInput, NotFound
from ml_workspace.playground_models import inference_artifact_names, prepare_model
from ml_workspace.prediction_explorer import load_predictions
from ml_workspace.predictions import PREDICTIONS_ARTIFACT
from ml_workspace.studio_recipes import EVIDENCE_NAME

# The historical publication convention is data in this projection. Additional
# reviewed registration formats can be recognized without adding an evaluator.
FITTED_ARTIFACTS = {"model.pkl": "pickle"}

REGISTRATIONS = " FROM artifacts a JOIN runs r ON r.id = a.run_id "
METADATA = """
    JOIN blobs b ON b.digest = a.digest
    JOIN experiments e ON e.id = r.experiment_id
    JOIN dataset_versions v ON v.id = r.dataset_version_id
    JOIN datasets d ON d.id = v.dataset_id
"""
FROM = REGISTRATIONS + METADATA
FIELDS = """
    SELECT r.id AS run_id, a.name, a.digest, b.size_bytes, r.started_at,
           e.id AS experiment_id, e.name AS experiment, v.id AS dataset_version_id,
           d.name AS dataset, r.parent_run_id,
           (SELECT p.value_json FROM parameters p
            WHERE p.run_id = r.id AND p.name = 'model') AS recorded_model
"""


def entry(row) -> dict:
    import json

    item = dict(row)
    name, digest, size = (item.pop(key) for key in ("name", "digest", "size_bytes"))
    recorded = json.loads(item.pop("recorded_model") or "null")
    item["label"] = (
        {
            "tree": "Decision tree",
            "logistic": "Logistic regression",
            "ridge": "Ridge regression",
            "kmeans": "K-Means",
            "decision-tree": "Decision tree",
            "sgd": "SGD classifier (log loss)",
        }.get(recorded, recorded)
        if isinstance(recorded, str)
        else name
    )
    return {
        **item,
        "reference": f"mlw:run:{item['run_id']}:artifact:{name}:sha256:{digest}",
        "artifact": {"name": name, "digest": digest, "size_bytes": size},
        "format": FITTED_ARTIFACTS[name],
    }


def model_page(service, *, q, run_id, experiment_id, dataset_version_id, limit, offset):
    names = ", ".join("?" for _ in FITTED_ARTIFACTS)
    predicates = ["r.status = 'COMPLETED'", f"a.name IN ({names})"]
    values = list(FITTED_ARTIFACTS)
    for column, value in (
        ("r.id", run_id),
        ("r.experiment_id", experiment_id),
        ("r.dataset_version_id", dataset_version_id),
    ):
        if value is not None:
            predicates.append(f"{column} = ?")
            values.append(value)
    if q and q.strip():
        pattern = search_pattern(q)
        predicates.append("""(
            r.id LIKE ? ESCAPE '!' OR a.name LIKE ? ESCAPE '!' OR a.digest LIKE ? ESCAPE '!'
            OR e.name LIKE ? ESCAPE '!' OR d.name LIKE ? ESCAPE '!'
            OR EXISTS (SELECT 1 FROM parameters p WHERE p.run_id = r.id AND p.name = 'model'
                       AND (CASE p.value_json
                           WHEN '"kmeans"' THEN 'K-Means'
                           WHEN '"tree"' THEN 'Decision tree'
                           WHEN '"logistic"' THEN 'Logistic regression'
                           ELSE p.value_json END) LIKE ? ESCAPE '!')
        )""")
        values.extend([pattern] * 6)
    where = " WHERE " + " AND ".join(predicates)
    with service.database.connect(read_only=True) as db:
        db.execute("BEGIN")
        source = FROM if q and q.strip() else REGISTRATIONS
        total = db.execute("SELECT count(*) " + source + where, values).fetchone()[0]
        order = " ORDER BY r.started_at DESC, r.id DESC, a.name"
        rows = db.execute(
            "WITH page AS MATERIALIZED (SELECT a.run_id, a.name "
            + source
            + where
            + order
            + " LIMIT ? OFFSET ?) "
            + FIELDS
            + " FROM page CROSS JOIN artifacts a ON a.run_id = page.run_id AND a.name = page.name"
            + " CROSS JOIN runs r ON r.id = a.run_id "
            + METADATA
            + order,
            (*values, limit, offset),
        ).fetchall()
    return {"items": [entry(row) for row in rows], "total": total, "limit": limit, "offset": offset}


def model_entry(service, run_id: str, name: str) -> dict:
    if name not in FITTED_ARTIFACTS:
        raise NotFound("Model registration not found.")
    with service.database.connect(read_only=True) as db:
        row = db.execute(
            FIELDS + FROM + " WHERE r.id = ? AND a.name = ? AND r.status = 'COMPLETED'",
            (run_id, name),
        ).fetchone()
    if row is None:
        raise NotFound("Model registration not found.")
    return entry(row)


def _state(state, reason=None):
    return {"state": state, "reason": reason}


def inspect_model(service, run_id, name, row_index=None):
    item = model_entry(service, run_id, name)
    run = service.run(
        run_id,
        artifact_names=tuple(
            dict.fromkeys((*inference_artifact_names(), PREDICTIONS_ARTIFACT, EVIDENCE_NAME))
        ),
    )
    registered = {artifact["name"]: artifact for artifact in run["artifacts"]}
    try:
        model = prepare_model(service, run)
    except (InvalidInput, IntegrityFailure, UnicodeError):
        model = "invalid_evidence"
    available = not isinstance(model, str)
    bound = available and model.fitted_artifact_name == name
    if available and not bound:
        model = "artifact_unbound"
    trace = model.decision_path if bound else None
    if row_index is not None:
        if trace is None:
            from ml_workspace.playground import PlaygroundError

            raise PlaygroundError(
                409,
                "decision_path_unavailable",
                "Decision path is unavailable.",
                reason=model if isinstance(model, str) else "method_unsupported",
            )
        return {
            **trace(row_index),
            "model_reference": item["reference"],
            "export_reference": model.reference,
            "export_digest": model.digest,
            "evaluator_revision": model.revision,
        }

    if trace is not None or (bound and model.studio):
        predictions = _state("verified")
    else:
        try:
            verified = load_predictions(service, run)
            predictions = (
                _state("verified") if verified else _state("unavailable", "evidence_absent")
            )
        except (InvalidInput, IntegrityFailure, UnicodeError):
            predictions = _state("invalid", "invalid_evidence")
    inference = (
        _state("available")
        if bound
        else _state("invalid" if model == "invalid_evidence" else "unavailable", model)
    )
    return {
        **item,
        "metrics": run["metrics"],
        "studio_evaluation": EVIDENCE_NAME in registered
        and "studio.config.v1" in run["parameters"],
        "capabilities": {
            "predictions": predictions,
            "inference": inference,
            "decision_path": _state("available")
            if trace
            else (_state("unavailable", "method_unsupported") if bound else inference),
        },
        "prediction_artifact": registered.get(PREDICTIONS_ARTIFACT),
        "inference": ({**model.metadata(run_id), "adapter": model.family} if bound else None),
    }
