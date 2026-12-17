"""Read models for the dashboard. Listing a workspace only reads SQLite metadata."""

import json
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Literal

from pydantic import FiniteFloat

from ml_workspace import reproduce
from ml_workspace.comparison import (
    METRICS,
    Record,
    compare,
    read_manifest,
    read_record,
    read_split,
    source_for_evaluation,
)
from ml_workspace.errors import IntegrityFailure, InvalidInput
from ml_workspace.reproduce import ABS_TOLERANCE
from ml_workspace.service import STUDIO_KEY, WorkspaceService, timestamp
from ml_workspace.studio_recipes import EVIDENCE_NAME

COMPARISON_REFERENCES = ("manifest.json", "split.json", "train.py", "reproduce.py")
DETAIL_REFERENCES = (
    *COMPARISON_REFERENCES,
    "model.pkl",
    "reproduction.json",
    "metric-history.json",
    EVIDENCE_NAME,
    "inference-model.v1.json",
    "validation-predictions.v1.json",
)

IRIS_TRAINING_SOURCE = "1abec325d3937c0be888001ac98b60639dbca20598f3d206633e19c95c315f58"
CLASSIFICATION_SOURCE_DIGESTS = reproduce.WINE_TRAINING_SOURCES | {
    IRIS_TRAINING_SOURCE,
    reproduce.RC4_RERUN_SOURCE,
    reproduce.PRE_LOGS_RERUN_SOURCE,
    reproduce.source_digest(Path(reproduce.__file__).read_bytes()),
}


def metric_units(run, digest):
    if (
        digest in CLASSIFICATION_SOURCE_DIGESTS
        and run["status"] == "COMPLETED"
        and all(0 <= run["metrics"].get(key, -1) <= 1 for key in METRICS)
    ):
        return {"validation_accuracy": "fraction", "validation_f1_macro": "unitless"}
    return {}


# Version-one labels use only immutable creation time (UTC) and run ID.
def label_sql(alias: str) -> str:
    return (
        f"'Run ' || replace(substr({alias}.started_at,1,19),'T',' ')"
        f" || ' UTC · ' || upper(substr({alias}.id,1,8))"
    )


RUN_TABLES = """
    FROM runs r
    LEFT JOIN runs parent ON parent.id = r.parent_run_id
    JOIN experiments e ON e.id = r.experiment_id
    JOIN dataset_versions v ON v.id = r.dataset_version_id
    JOIN datasets d ON d.id = v.dataset_id
"""

RUN_COLUMNS = f"""
    {label_sql("r")} AS display_label, {label_sql("parent")} AS parent_label,
    r.*, e.name AS experiment_name, d.name AS dataset_name,
    (SELECT digest FROM artifacts WHERE run_id=r.id AND name=CASE WHEN r.parent_run_id IS NULL
        THEN 'train.py' ELSE 'reproduce.py' END) AS source_digest,
    (SELECT count(*) FROM artifacts WHERE run_id = r.id) AS artifact_count
"""


class ReproductionReport(Record):
    run_id: str
    parent_run_id: str
    absolute_tolerance: FiniteFloat
    absolute_errors: dict[str, FiniteFloat]
    matched: bool


def search_pattern(query: str) -> str:
    """Treat wildcard characters in a file or experiment name as literal text."""
    escaped = query.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


class WorkspaceExplorer:
    def __init__(self, service: WorkspaceService):
        self.service = service
        self._summaries = OrderedDict()
        self._cache_lock = Lock()
        # Serialize checks; list reads never acquire this I/O lock.
        self._verify_lock = Lock()

    def summary(self, run):
        if not run["parent_run_id"]:
            return None
        with self._cache_lock:
            cached = self._summaries.get(run["id"])
            if cached:
                return cached
        return {
            "outcome": "not_checked",
            "verified_at": None,
            "reason": "awaiting_verification" if run["status"] == "COMPLETED" else "unfinished",
        }

    def verify(self, run):
        with self._verify_lock:
            previous = self.summary(run)
            summary = {
                "outcome": "not_checked",
                "reason": (
                    "evidence_invalid"
                    if any(a["name"] == "reproduction.json" for a in run["artifacts"])
                    else "missing_report"
                ),
                "verified_at": previous["verified_at"],
            }
            try:
                report = self._reproduction_report(run)
                summary = {
                    "outcome": "reproduced" if report.matched else "differs",
                    "verified_at": timestamp(),
                    "reason": None,
                    "absolute_tolerance": report.absolute_tolerance,
                }
                return report
            finally:
                with self._cache_lock:
                    self._summaries[run["id"]] = summary
                    self._summaries.move_to_end(run["id"])
                    if len(self._summaries) > 512:
                        self._summaries.popitem(last=False)

    def _page(
        self,
        columns,
        tables,
        order,
        params,
        limit,
        offset,
        *,
        page_sql=None,
        from_end_sql=None,
        include_run_values=False,
    ):
        if page_sql is None:
            page_sql = f"SELECT {columns} {tables} ORDER BY {order} LIMIT :limit OFFSET :offset"
        with self.service.database.connect() as conn:
            # Count and results must describe the same snapshot during concurrent writes.
            conn.execute("BEGIN")
            total = conn.execute(f"SELECT count(*) {tables}", params).fetchone()[0]
            window = {"limit": limit, "offset": offset}
            if from_end_sql is not None and offset < total:
                size = min(limit, total - offset)
                remaining = total - offset - size
                if remaining < offset:
                    # Read from the closer end, then return the original order.
                    page_sql = from_end_sql
                    window = {"limit": size, "offset": remaining}
            rows = conn.execute(page_sql, {**params, **window}).fetchall()
            items = [dict(row) for row in rows]
            if include_run_values and items:
                self._attach_run_values(conn, items)
                for row in items:
                    row["metric_units"] = metric_units(row, row.pop("source_digest"))
                    row["reproduction_summary"] = self.summary(row)
        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    @staticmethod
    def _attach_run_values(conn, items):
        # Fetch values for one page together and preserve SQLite REAL precision end-to-end.
        by_id = {row["id"]: row for row in items}
        ids = tuple(by_id)
        placeholders = ", ".join("?" for _ in ids)
        for row in items:
            row.update(parameters={}, metrics={})
        for run_id, name, encoded in conn.execute(
            f"SELECT run_id, name, value_json FROM parameters WHERE run_id IN ({placeholders})", ids
        ):
            by_id[run_id]["parameters"][name] = json.loads(encoded)
        for run_id, name, value in conn.execute(
            f"SELECT run_id, name, value FROM metrics WHERE run_id IN ({placeholders})", ids
        ):
            by_id[run_id]["metrics"][name] = value

    def overview(self):
        with self.service.database.connect() as conn:
            row = conn.execute("""
                SELECT count(*) AS runs, count(*) FILTER (WHERE status='COMPLETED') AS completed,
                    count(*) FILTER (WHERE status='RUNNING') AS running,
                    count(*) FILTER (WHERE status='FAILED') AS failed,
                    (SELECT count(*) FROM experiments) AS experiments,
                    (SELECT count(*) FROM datasets) AS datasets,
                    (SELECT count(*) FROM dataset_versions) AS dataset_versions,
                    (SELECT count(*) FROM artifacts) AS artifacts
                FROM runs
            """).fetchone()
        return dict(row)

    def runs(
        self,
        *,
        q: str,
        status: str | None,
        experiment_id: str | None,
        dataset_version_id: str | None,
        parent_run_id: str | None,
        sort: Literal["newest", "oldest"],
        limit: int,
        offset: int,
    ):
        filters = []
        params = {}
        if q.strip():
            filters.append(f"""(
                {label_sql("r")} LIKE :q ESCAPE '!' OR
                e.name LIKE :q ESCAPE '!' OR d.name LIKE :q ESCAPE '!' OR r.id LIKE :q ESCAPE '!'
                OR EXISTS (SELECT 1 FROM parameters p WHERE p.run_id=r.id AND p.name='model'
                    AND (json_extract(p.value_json, '$') LIKE :q ESCAPE '!'
                    OR CASE json_extract(p.value_json, '$')
                        WHEN 'logistic' THEN 'Logistic regression'
                        WHEN 'tree' THEN 'Decision tree'
                        WHEN 'SGDClassifier' THEN 'Stochastic gradient classifier'
                    END LIKE :q ESCAPE '!'))
            )""")
            params["q"] = search_pattern(q)
        for field, value in (
            ("status", status),
            ("experiment_id", experiment_id),
            ("dataset_version_id", dataset_version_id),
            ("parent_run_id", parent_run_id),
        ):
            if value is not None:
                filters.append(f"r.{field} = :{field}")
                params[field] = value
        tables = RUN_TABLES + (" WHERE " + " AND ".join(filters) if filters else "")
        oldest = "r.started_at, r.id"
        newest = "r.started_at DESC, r.id DESC"
        order, opposite = (newest, oldest) if sort == "newest" else (oldest, newest)

        def page_query(selection_order: str) -> str:
            return f"""
                SELECT {RUN_COLUMNS} {RUN_TABLES}
                WHERE r.id IN (
                    SELECT r.id {tables}
                    ORDER BY {selection_order} LIMIT :limit OFFSET :offset
                )
                ORDER BY {order}
            """

        return self._page(
            RUN_COLUMNS,
            tables,
            order,
            params,
            limit,
            offset,
            include_run_values=True,
            page_sql=page_query(order),
            from_end_sql=page_query(opposite),
        )

    def metric_keys(self, q, experiment_id, limit, offset):
        tables = """FROM (SELECT DISTINCT m.name FROM metrics m JOIN runs r ON r.id=m.run_id
                    WHERE (:experiment IS NULL OR r.experiment_id=:experiment)
                    AND m.name LIKE :q ESCAPE '!')"""
        return self._page(
            "name",
            tables,
            "name",
            {"experiment": experiment_id, "q": search_pattern(q)},
            limit,
            offset,
        )

    def experiments(self, q: str, limit: int, offset: int):
        tables = "FROM experiments e WHERE e.name LIKE :q ESCAPE '!' OR e.id LIKE :q ESCAPE '!'"
        order = "e.name COLLATE NOCASE, e.id"
        return self._page(
            "e.*",
            tables,
            order,
            {"q": search_pattern(q)},
            limit,
            offset,
            page_sql=f"""
                SELECT e.* FROM (
                    WITH page AS MATERIALIZED (
                        SELECT e.* {tables} ORDER BY {order} LIMIT :limit OFFSET :offset
                    ), run_counts AS (
                        SELECT r.experiment_id, count(*) AS run_count
                        FROM runs r CROSS JOIN page p ON p.id = r.experiment_id
                        GROUP BY r.experiment_id
                    )
                    SELECT p.*, COALESCE(c.run_count, 0) AS run_count
                    FROM page p LEFT JOIN run_counts c ON c.experiment_id = p.id
                ) e ORDER BY {order}
            """,
        )

    def versions(self, q: str, limit: int, offset: int):
        return self._page(
            """v.*, d.name AS dataset_name, b.size_bytes,
                (SELECT count(*) FROM runs r WHERE r.dataset_version_id = v.id) AS run_count""",
            """FROM dataset_versions v JOIN datasets d ON d.id=v.dataset_id
                JOIN blobs b ON b.digest=v.digest
                WHERE d.name LIKE :q ESCAPE '!' OR v.source_name LIKE :q ESCAPE '!'
                   OR v.id LIKE :q ESCAPE '!' OR v.digest LIKE :q ESCAPE '!'""",
            "v.created_at DESC, v.id DESC",
            {"q": search_pattern(q)},
            limit,
            offset,
        )

    def _reproduction_report(self, run: dict) -> ReproductionReport:
        report = read_record(
            run, self.service.read_artifact, "reproduction.json", ReproductionReport
        )
        if (report.run_id, report.parent_run_id) != (run["id"], run["parent_run_id"]):
            raise InvalidInput("The reproduction report identifies a different run or parent.")
        parent = self.service.run(run["parent_run_id"], artifact_names=COMPARISON_REFERENCES)
        comparison = compare(parent, run, self.service.read_artifact)
        if not comparison["comparable"]:
            raise InvalidInput("Parent scores cannot be compared under the recorded conditions.")
        errors = {key: abs(comparison["delta_right_minus_left"][key]) for key in METRICS}
        matched = all(error <= ABS_TOLERANCE for error in errors.values())
        if (
            report.absolute_tolerance != ABS_TOLERANCE
            or report.absolute_errors != errors
            or report.matched != matched
        ):
            raise InvalidInput("The reproduction report disagrees with the recorded score check.")
        return report

    def detail(self, run_id: str, *, compact: bool = False):
        run = self.service.run(
            run_id,
            artifact_names=DETAIL_REFERENCES if compact else None,
            include_artifact_count=compact,
        )
        manifest = split_counts = None
        issues = []
        studio = STUDIO_KEY in run["parameters"]
        source = {}
        if studio:
            if run["status"] != "COMPLETED":
                issues.append("Studio publishes evaluation evidence after successful training.")
            elif not any(entry["name"] == EVIDENCE_NAME for entry in run["artifacts"]):
                issues.append("Studio evaluation evidence is missing.")
        else:
            try:
                manifest = read_manifest(run, self.service.read_artifact).model_dump(mode="json")
            except (InvalidInput, IntegrityFailure) as exc:
                issues.append(str(exc))
            try:
                split = read_split(run, self.service.read_artifact)
                split_counts = {
                    part: len(getattr(split, part)) for part in ("train", "validation", "test")
                }
            except (InvalidInput, IntegrityFailure) as exc:
                issues.append(str(exc))
            try:
                source = source_for_evaluation(run)
            except InvalidInput as exc:
                issues.append(str(exc))

        reproduction = reproduction_issue = None
        if run["parent_run_id"] and run["status"] == "COMPLETED":
            try:
                reproduction = self.verify(run).model_dump()
            except (InvalidInput, IntegrityFailure) as exc:
                reproduction_issue = str(exc)

        with self.service.database.connect() as conn:
            conn.execute("BEGIN")
            identity = conn.execute(
                f"""SELECT {label_sql("r")} AS display_label, {label_sql("parent")} AS parent_label,
                    CASE WHEN ?='FAILED' THEN (
                        SELECT json_object('message', message, 'recorded_at', recorded_at)
                        FROM run_logs WHERE run_id=r.id AND level='ERROR'
                        ORDER BY sequence DESC LIMIT 1
                    ) END AS failure_log
                    {RUN_TABLES} WHERE r.id=?""",
                (run["status"], run_id),
            ).fetchone()
            child_count = conn.execute(
                "SELECT count(*) FROM runs WHERE parent_run_id=?", (run_id,)
            ).fetchone()[0]
            children = conn.execute(
                f"""SELECT id, status, started_at, {label_sql("runs")} AS display_label
                FROM runs WHERE parent_run_id=?
                ORDER BY started_at DESC, id DESC LIMIT 25""",
                (run_id,),
            ).fetchall()
        labels = dict(identity)
        failure = labels.pop("failure_log")
        if compact:
            run["artifact_references"] = {entry["name"]: entry for entry in run.pop("artifacts")}
        return {
            **run,
            **labels,
            "metric_units": metric_units(run, source.get("digest")) if not issues else {},
            "manifest": manifest,
            **({"failure_log": json.loads(failure)} if failure is not None else {}),
            "split_counts": split_counts,
            "evidence_issue": " ".join(issues) or None,
            "reproduction": reproduction,
            "reproduction_summary": self.summary(run),
            "reproduction_issue": reproduction_issue,
            "child_runs": [dict(row) for row in children],
            "child_count": child_count,
        }
