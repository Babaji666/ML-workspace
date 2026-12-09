"""Application rules shared by API operations."""

import json
from datetime import UTC, datetime
from typing import BinaryIO
from uuid import uuid4

from ml_workspace.database import Database
from ml_workspace.errors import Conflict, InvalidInput, NotFound
from ml_workspace.storage import BlobStore, DamagedBlob, MissingBlob, Workspace

STUDIO_KEY = "studio.config.v1"


def timestamp() -> str:
    return datetime.now(UTC).isoformat()


class WorkspaceService:
    def __init__(self, workspace: Workspace):
        self.database = Database(workspace)
        self.store = BlobStore(workspace)

    def ingest(self, source: BinaryIO, name: str, source_name: str, operation_id: str) -> dict:
        digest, size = self.store.put(source, require_csv=True)
        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                """SELECT v.id, v.digest, d.name FROM dataset_versions v
                JOIN datasets d ON d.id = v.dataset_id WHERE v.operation_id = ?""",
                (operation_id,),
            ).fetchone()
            if existing:
                if existing["digest"] != digest or existing["name"] != name:
                    raise Conflict("This operation ID was already used for a different import.")
                version_id = existing["id"]
            else:
                connection.execute(
                    "INSERT OR IGNORE INTO datasets(id, name) VALUES (?, ?)",
                    (uuid4().hex, name),
                )
                dataset_id = connection.execute(
                    "SELECT id FROM datasets WHERE name = ?", (name,)
                ).fetchone()["id"]
                connection.execute(
                    "INSERT OR IGNORE INTO blobs(digest, size_bytes) VALUES (?, ?)", (digest, size)
                )
                version_id = uuid4().hex
                connection.execute(
                    "INSERT INTO dataset_versions VALUES (?, ?, ?, ?, ?, ?)",
                    (version_id, dataset_id, digest, source_name, timestamp(), operation_id),
                )
        return self.dataset_version(version_id)

    def dataset_version(self, version_id: str) -> dict:
        with self.database.connect() as connection:
            return self._dataset_version(connection, version_id)

    @staticmethod
    def _dataset_version(connection, version_id: str) -> dict:
        row = connection.execute(
            """SELECT v.*, d.name AS dataset_name, b.size_bytes
            FROM dataset_versions v JOIN datasets d ON d.id = v.dataset_id
            JOIN blobs b ON b.digest = v.digest WHERE v.id = ?""",
            (version_id,),
        ).fetchone()
        if row is None:
            raise NotFound("Dataset version does not exist.")
        return {**dict(row), "format": "csv", "encoding": "utf-8-sig", "delimiter": ","}

    def create_run(
        self,
        version_id: str,
        experiment: str,
        parent_run_id: str | None = None,
        *,
        rerun_operation_id: str | None = None,
    ) -> dict:
        if rerun_operation_id is not None and parent_run_id is None:
            raise InvalidInput("A rerun operation requires a parent run.")
        version = self.dataset_version(version_id)
        self.store.verify(version["digest"])
        run_id = uuid4().hex
        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT OR IGNORE INTO experiments(id, name) VALUES (?, ?)",
                (uuid4().hex, experiment),
            )
            experiment_id = connection.execute(
                "SELECT id FROM experiments WHERE name = ?", (experiment,)
            ).fetchone()["id"]
            if parent_run_id is not None:
                parent = connection.execute(
                    "SELECT status, experiment_id, dataset_version_id FROM runs WHERE id = ?",
                    (parent_run_id,),
                ).fetchone()
                if parent is None:
                    raise NotFound("Parent run does not exist.")
                if tuple(parent) != ("COMPLETED", experiment_id, version_id):
                    raise Conflict(
                        "Reruns require a completed parent with the same experiment and data."
                    )
            connection.execute(
                """INSERT INTO runs (id, experiment_id, dataset_version_id, status,
                started_at, parent_run_id) VALUES (?, ?, ?, 'RUNNING', ?, ?)""",
                (run_id, experiment_id, version_id, timestamp(), parent_run_id),
            )
            if rerun_operation_id is not None:
                inserted = connection.execute(
                    "INSERT OR IGNORE INTO rerun_operations(operation_id, run_id) VALUES (?, ?)",
                    (rerun_operation_id, run_id),
                )
                if inserted.rowcount != 1:
                    raise Conflict(
                        "This rerun operation already has a child. Retry the original request."
                    )
        return self.run(run_id)

    def rerun_result(self, parent_run_id: str, operation_id: str) -> dict | None:
        with self.database.connect(read_only=True) as connection:
            child = connection.execute(
                """SELECT r.id, r.parent_run_id, r.status FROM rerun_operations op
                JOIN runs r ON r.id = op.run_id WHERE op.operation_id = ?""",
                (operation_id,),
            ).fetchone()
        if child is None:
            return None
        if child["parent_run_id"] != parent_run_id:
            raise Conflict("This rerun operation belongs to a different parent run.")
        if child["status"] == "FAILED":
            raise InvalidInput(
                f"The previous rerun failed. Open run {child['id']} to inspect its logs."
            )
        if child["status"] != "COMPLETED":
            raise Conflict(
                f"Run {child['id']} already exists. Check its status and logs before retrying."
            )
        return json.loads(self.read_artifact(child["id"], "reproduction.json"))

    def run(
        self,
        run_id: str,
        *,
        artifact_names: tuple[str, ...] | None = None,
        include_artifact_count: bool = False,
    ) -> dict:
        with self.database.connect() as connection:
            connection.execute("BEGIN")
            row = connection.execute(
                """SELECT r.*, e.name AS experiment_name FROM runs r
                JOIN experiments e ON e.id = r.experiment_id WHERE r.id = ?""",
                (run_id,),
            ).fetchone()
            if row is None:
                raise NotFound("Run does not exist.")
            parameters = {
                item["name"]: json.loads(item["value_json"])
                for item in connection.execute(
                    "SELECT * FROM parameters WHERE run_id = ?", (run_id,)
                )
            }
            metrics = {
                item["name"]: item["value"]
                for item in connection.execute("SELECT * FROM metrics WHERE run_id = ?", (run_id,))
            }
            artifact_filter = ""
            bindings = (run_id,)
            if artifact_names is not None:
                placeholders = ", ".join("?" for _ in artifact_names)
                artifact_filter = f" AND a.name IN ({placeholders})"
                bindings += artifact_names
            artifacts = [
                dict(item)
                for item in connection.execute(
                    f"""SELECT a.name, a.digest, b.size_bytes FROM artifacts a
                JOIN blobs b ON a.digest = b.digest WHERE run_id = ?{artifact_filter}
                ORDER BY a.name""",
                    bindings,
                )
            ]
            count = (
                {
                    "artifact_count": connection.execute(
                        "SELECT count(*) FROM artifacts WHERE run_id=?", (run_id,)
                    ).fetchone()[0]
                }
                if include_artifact_count
                else {}
            )
            dataset = self._dataset_version(connection, row["dataset_version_id"])
        return {
            **dict(row),
            "parameters": parameters,
            "metrics": metrics,
            "artifacts": artifacts,
            "dataset_version": dataset,
            **count,
        }

    def artifact_page(self, run_id: str, limit: int, offset: int) -> dict:
        with self.database.connect(read_only=True) as connection:
            connection.execute("BEGIN")
            if connection.execute("SELECT 1 FROM runs WHERE id=?", (run_id,)).fetchone() is None:
                raise NotFound("Run does not exist.")
            total = connection.execute(
                "SELECT count(*) FROM artifacts WHERE run_id=?", (run_id,)
            ).fetchone()[0]
            items = (
                []
                if offset >= total
                else [
                    dict(row)
                    for row in connection.execute(
                        """SELECT a.name, a.digest, b.size_bytes FROM artifacts a
                    JOIN blobs b ON b.digest=a.digest WHERE a.run_id=?
                    ORDER BY a.name LIMIT ? OFFSET ?""",
                        (run_id, limit, offset),
                    )
                ]
            )
        return {"items": items, "total": total, "offset": offset, "limit": limit}

    def log_values(self, run_id: str, parameters: dict, metrics: dict) -> dict:
        if any(name.startswith("studio.") for name in parameters):
            raise InvalidInput("Studio parameters are reserved for Training Studio.")
        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._require_running(connection, run_id)
            for name, value in parameters.items():
                encoded = json.dumps(value, allow_nan=False)
                existing = connection.execute(
                    "SELECT value_json FROM parameters WHERE run_id = ? AND name = ?",
                    (run_id, name),
                ).fetchone()
                if existing and existing[0] != encoded:
                    raise Conflict(f"Parameter '{name}' already has a different value.")
                connection.execute(
                    "INSERT OR IGNORE INTO parameters VALUES (?, ?, ?)", (run_id, name, encoded)
                )
            for name, value in metrics.items():
                existing = connection.execute(
                    "SELECT value FROM metrics WHERE run_id = ? AND name = ?", (run_id, name)
                ).fetchone()
                if existing and existing[0] != value:
                    raise Conflict(f"Metric '{name}' already has a different value.")
                connection.execute(
                    "INSERT OR IGNORE INTO metrics VALUES (?, ?, ?)", (run_id, name, value)
                )
        return self.run(run_id)

    def append_log(self, run_id: str, event_id: str, level: str, message: str) -> dict:
        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            prior = connection.execute(
                "SELECT * FROM run_logs WHERE run_id=? AND event_id=?", (run_id, event_id)
            ).fetchone()
            if prior:
                if (prior["level"], prior["message"]) != (level, message):
                    raise Conflict("This event ID already identifies a different message.")
                return dict(prior)
            self._require_running(connection, run_id)
            return dict(
                connection.execute(
                    """INSERT INTO run_logs(run_id,event_id,recorded_at,level,message)
                    VALUES(?,?,?,?,?) RETURNING *""",
                    (run_id, event_id, timestamp(), level, message),
                ).fetchone()
            )

    def list_logs(self, run_id: str, after: int, limit: int) -> dict:
        with self.database.connect() as connection:
            if connection.execute("SELECT 1 FROM runs WHERE id=?", (run_id,)).fetchone() is None:
                raise NotFound("Run does not exist.")
            rows = connection.execute(
                "SELECT * FROM run_logs WHERE run_id=? AND sequence>? ORDER BY sequence LIMIT ?",
                (run_id, after, limit + 1),
            ).fetchall()
        items = [dict(row) for row in rows[:limit]]
        return {
            "items": items,
            "has_more": len(rows) > limit,
            "next_after": items[-1]["sequence"] if items else after,
        }

    def finish(self, run_id: str, status: str, error_message: str | None = None) -> dict:
        if error_message is not None and status != "FAILED":
            raise InvalidInput("An error message requires FAILED status.")
        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise NotFound("Run does not exist.")
            if row["status"] == status:
                if error_message is not None:
                    previous = connection.execute(
                        "SELECT message FROM run_logs WHERE run_id=? AND event_id='failure'",
                        (run_id,),
                    ).fetchone()
                    if previous is None or previous["message"] != error_message:
                        raise Conflict("Run already finished with a different failure record.")
                return self.run(run_id)
            self._require_running(connection, run_id)
            if error_message is not None:
                connection.execute(
                    """INSERT INTO run_logs(run_id,event_id,recorded_at,level,message)
                    VALUES(?, 'failure', ?, 'ERROR', ?)""",
                    (run_id, timestamp(), error_message),
                )
            connection.execute(
                "UPDATE runs SET status = ?, ended_at = ? WHERE id = ?",
                (status, timestamp(), run_id),
            )
        return self.run(run_id)

    @staticmethod
    def _require_running(connection, run_id: str) -> None:
        row = connection.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise NotFound("Run does not exist.")
        if row["status"] != "RUNNING":
            raise Conflict("Run has finished. Create a new run to record new results.")
        if connection.execute(
            "SELECT 1 FROM run_logs WHERE run_id=? AND event_id='studio.claim'",
            (run_id,),
        ).fetchone():
            raise Conflict("Training Studio owns this run.")
        if connection.execute(
            "SELECT 1 FROM run_logs WHERE run_id=? AND event_id='llm.claim'",
            (run_id,),
        ).fetchone():
            raise Conflict("LLM Laboratory owns this run.")

    def save_artifact(self, run_id: str, name: str, source: BinaryIO) -> dict:
        with self.database.connect() as connection:
            self._require_running(connection, run_id)
        digest, size = self.store.put(source)
        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._require_running(connection, run_id)
            existing = connection.execute(
                "SELECT digest FROM artifacts WHERE run_id = ? AND name = ?", (run_id, name)
            ).fetchone()
            if existing and existing["digest"] != digest:
                raise Conflict("This artifact name already refers to different content.")
            connection.execute("INSERT OR IGNORE INTO blobs VALUES (?, ?)", (digest, size))
            connection.execute(
                "INSERT OR IGNORE INTO artifacts VALUES (?, ?, ?)", (run_id, name, digest)
            )
        return {"name": name, "digest": digest, "size_bytes": size}

    def artifact_digest(self, run_id: str, name: str) -> str:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT digest FROM artifacts WHERE run_id = ? AND name = ?", (run_id, name)
            ).fetchone()
        if row is None:
            raise NotFound("Run artifact does not exist.")
        return row["digest"]

    def read_artifact(self, run_id: str, name: str) -> bytes:
        digest = self.artifact_digest(run_id, name)
        self.store.verify(digest)
        return self.store.path(digest).read_bytes()

    def check(self) -> dict:
        """Report all observed integrity findings without mutating the workspace."""
        with self.database.connect(read_only=True) as connection:
            expected = {row[0] for row in connection.execute("SELECT digest FROM blobs")}
        missing = []
        damaged = []
        for digest in sorted(expected):
            try:
                self.store.verify(digest)
            except MissingBlob as error:
                missing.append({"digest": digest, "message": str(error)})
            except DamagedBlob as error:
                damaged.append({"digest": digest, "message": str(error)})
        published, temporary = self.store.inventory()
        orphans = sorted(published - expected)
        status = "healthy"
        if missing or damaged:
            status = "faults"
        elif orphans or temporary:
            status = "warnings"
        return {
            "status": status,
            "verified_blobs": len(expected) - len(missing) - len(damaged),
            "counts": {
                "missing": len(missing),
                "damaged": len(damaged),
                "unreferenced": len(orphans),
                "temporary": len(temporary),
            },
            "missing_blobs": missing,
            "damaged_blobs": damaged,
            "orphan_blobs": orphans,
            "temporary_files": temporary,
        }
