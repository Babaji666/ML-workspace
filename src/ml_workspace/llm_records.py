"""Store language experiments as ordinary runs with task-specific evidence."""

import csv
import io
import json
from uuid import uuid4

from ml_workspace.errors import Conflict, InvalidInput, NotFound
from ml_workspace.llm_contracts import BODY_BYTES, encode, prompt_digest
from ml_workspace.prediction_explorer import _verified_bytes
from ml_workspace.service import timestamp

EVIDENCE = "language-generation.v1.json"
SELECT = """
SELECT r.id, r.status, r.started_at, r.ended_at, r.dataset_version_id, p.value_json
FROM runs r JOIN run_logs l ON l.run_id=r.id AND l.event_id='llm.claim'
JOIN parameters p ON p.run_id=r.id AND p.name='llm.config.v1'
"""


def pending(db):
    return (
        db.execute(
            """SELECT 1 FROM runs r JOIN run_logs l ON l.run_id=r.id
        WHERE r.status='RUNNING' AND l.event_id='llm.claim' LIMIT 1"""
        ).fetchone()
        is not None
    )


def details(service, operation):
    with service.database.connect(read_only=True) as db:
        row = db.execute(SELECT + " WHERE r.id=?", (operation,)).fetchone()
        if row is None:
            raise NotFound("Language experiment does not exist.")
        result = item(row)
        if row["status"] != "RUNNING":
            version = service.dataset_version(row["dataset_version_id"])
            if version["digest"] != result["configuration"]["dataset_digest"]:
                raise InvalidInput("Language prompt dataset binding failed.")
            content = _verified_bytes(service, version, BODY_BYTES * 2).decode("utf-8")
            inputs = list(csv.DictReader(io.StringIO(content, newline="")))
            digests = [prompt_digest(value["system"], value["prompt"]) for value in inputs]
            if digests != result["configuration"]["prompts"]:
                raise InvalidInput("Language prompt identity failed.")
            result["inputs"] = inputs
            evidence = service.run(operation, artifact_names=(EVIDENCE,))["artifacts"]
            if len(evidence) != 1:
                raise InvalidInput("Language-generation evidence is incomplete.")
            result["evidence"] = json.loads(_verified_bytes(service, evidence[0], BODY_BYTES * 2))
            document = result["evidence"]
            if document["run_id"] != operation or (
                document.get("dataset_digest") is not None
                and document["dataset_digest"] != version["digest"]
            ):
                raise InvalidInput("Language-generation evidence binding failed.")
    return result


def item(row):
    return {
        "id": row["id"],
        "state": row["status"].lower() if row["status"] != "RUNNING" else "termination_unconfirmed",
        "started_at": row["started_at"],
        "ended_at": row["ended_at"],
        "dataset_version_id": row["dataset_version_id"],
        "configuration": json.loads(row["value_json"]),
    }


def history(service, limit, offset):
    with service.database.connect(read_only=True) as db:
        rows = db.execute(
            SELECT + " ORDER BY r.started_at DESC,r.id DESC LIMIT ? OFFSET ?",
            (
                limit + 1,
                offset,
            ),
        ).fetchall()
    return {"items": [item(row) for row in rows[:limit]], "has_more": len(rows) > limit}


def claim(service, request):
    operation = request.operation_id.hex
    settings = request.model_dump(mode="json", exclude={"system", "prompt", "reference", "cases"})
    cases = request.inputs()
    settings["prompts"] = [prompt_digest(case.system, case.prompt) for case in cases]
    rows = io.StringIO(newline="")
    writer = csv.writer(rows)
    writer.writerow(["case", "system", "prompt", "reference_present", "reference"])
    for index, case in enumerate(cases):
        writer.writerow(
            [index, case.system, case.prompt, int(case.reference is not None), case.reference]
        )
    prompt_bytes = rows.getvalue().encode("utf-8")
    settings["dataset_digest"], size = service.store.put(io.BytesIO(prompt_bytes), require_csv=True)
    serialized = encode(settings).decode()
    with service.database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute(SELECT + " WHERE r.id=?", (operation,)).fetchone()
        if prior is not None:
            if prior["value_json"] != serialized:
                raise Conflict("Operation ID is bound to another language experiment.")
            return False
        if db.execute("SELECT 1 FROM runs WHERE id=?", (operation,)).fetchone():
            raise Conflict("Operation ID already identifies a run.")
        if (
            pending(db)
            or db.execute(
                """SELECT 1 FROM runs r JOIN run_logs l ON r.id=l.run_id
            WHERE r.status='RUNNING' AND l.event_id='studio.claim' LIMIT 1"""
            ).fetchone()
        ):
            raise Conflict("Local execution is busy or termination is unconfirmed.")
        dataset_name = "LLM Laboratory prompt inputs"
        db.execute("INSERT OR IGNORE INTO datasets VALUES (?,?)", (uuid4().hex, dataset_name))
        dataset = db.execute("SELECT id FROM datasets WHERE name=?", (dataset_name,)).fetchone()
        db.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (settings["dataset_digest"], size))
        version_id = uuid4().hex
        db.execute(
            "INSERT INTO dataset_versions VALUES (?,?,?,?,?,?)",
            (
                version_id,
                dataset["id"],
                settings["dataset_digest"],
                "prompts.csv",
                timestamp(),
                "llm." + operation,
            ),
        )
        name = "LLM Laboratory"
        db.execute("INSERT OR IGNORE INTO experiments VALUES (?,?)", (uuid4().hex, name))
        experiment = db.execute("SELECT id FROM experiments WHERE name=?", (name,)).fetchone()
        db.execute(
            """INSERT INTO runs(id,experiment_id,dataset_version_id,status,started_at)
            VALUES(?,?,?,'RUNNING',?)""",
            (operation, experiment["id"], version_id, timestamp()),
        )
        db.execute("INSERT INTO parameters VALUES (?, 'llm.config.v1', ?)", (operation, serialized))
        db.execute(
            """INSERT INTO run_logs(run_id,event_id,recorded_at,level,message)
            VALUES(?, 'llm.claim', ?, 'INFO', 'Language experiment ownership reserved.')""",
            (operation, timestamp()),
        )
    return True


def publish(service, operation, state, evidence):
    blob = encode({"version": 1, "run_id": operation, "state": state, **evidence})
    if len(blob) > BODY_BYTES * 2:
        raise InvalidInput("Language-generation evidence exceeds the storage budget.")
    digest, size = service.store.put(io.BytesIO(blob))
    with service.database.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(SELECT + " WHERE r.id=?", (operation,)).fetchone()
        if row is None or row["status"] != "RUNNING":
            raise Conflict("Language experiment no longer holds the reservation.")
        db.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (digest, size))
        db.execute("INSERT INTO artifacts VALUES (?,?,?)", (operation, EVIDENCE, digest))
        db.execute(
            "UPDATE runs SET status=?,ended_at=? WHERE id=?",
            ("COMPLETED" if state == "completed" else "FAILED", timestamp(), operation),
        )
