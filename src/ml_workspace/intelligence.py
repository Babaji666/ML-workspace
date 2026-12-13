"""Read-only, revision-bound projections. Never accept SQL or navigation targets."""

import asyncio
import hashlib
import json
import re
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.comparison import METRICS, compare
from ml_workspace.errors import WorkspaceError
from ml_workspace.model_registry import FITTED_ARTIFACTS, inspect_model

Id = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
Kind = Literal["all", "dataset", "experiment", "run", "model", "studio", "lab"]


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    q: str = Field(min_length=1, max_length=512)
    kind: Kind = "all"
    dataset: Id | None = None
    experiment: Id | None = None
    status: Literal["COMPLETED", "FAILED", "RUNNING"] | None = None
    runs: list[Id] = Field(default_factory=list, max_length=2)
    limit: int = Field(20, ge=1, le=50)
    offset: int = Field(0, ge=0, le=100000)


REQUEST_SCHEMA = {
    "requestBody": {
        "required": True,
        "content": {"application/json": {"schema": Query.model_json_schema()}},
    }
}


async def read_query(request: Request) -> Query:
    data = bytearray()
    try:
        if request.headers.get("content-type", "").partition(";")[0].lower() != "application/json":
            raise ValueError
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                if len(data) + len(chunk) > 8192:
                    raise ValueError
                data.extend(chunk)
        raw = data.decode("utf-8")
        check_depth(raw)
        return Query.model_validate(json.loads(raw, object_pairs_hook=unique_fields))
    except (ValueError, TimeoutError) as exc:
        raise HTTPException(422, "Invalid or oversized evidence request.") from exc


RequestQuery = Annotated[Query, Depends(read_query)]


class Evidence(BaseModel):
    id: str
    kind: str
    title: str
    detail: str
    field: str
    href: str
    revision: str
    workspace: str
    citation: str
    digest: str | None = None


class Answer(BaseModel):
    state: Literal[
        "answered",
        "matches",
        "unsupported",
        "unavailable",
        "ambiguous",
        "insufficient_evidence",
        "incompatible",
    ]
    message: str
    items: list[Evidence] = Field(default_factory=list)
    more: bool = False


# Each projection has one row per source. Metadata only, no arbitrary parameters or logs.
RUN_SQL = """SELECT r.id, e.name title, d.name || ' · ' || r.status detail,
r.dataset_version_id dataset, r.experiment_id experiment, r.status, NULL digest
FROM runs r JOIN experiments e ON e.id=r.experiment_id
JOIN dataset_versions v ON v.id=r.dataset_version_id JOIN datasets d ON d.id=v.dataset_id"""
SOURCES = {
    "dataset": (
        """SELECT v.id,d.name title,v.created_at detail,v.id dataset,NULL experiment,
NULL status,v.digest FROM dataset_versions v JOIN datasets d ON d.id=v.dataset_id""",
        "dataset_versions.id, datasets.name, created_at, digest",
        "#/datasets?version=",
    ),
    "experiment": (
        "SELECT id,name title,'Experiment' detail,NULL dataset,id experiment,"
        "NULL status,NULL digest FROM experiments",
        "experiments.name",
        "#/runs?experiment_id=",
    ),
    "run": (RUN_SQL, "runs.status, experiment_id, dataset_version_id", "#/runs/"),
    "model": (
        RUN_SQL.replace("NULL digest", "a.digest").replace(
            "e.name title", "coalesce(json_extract(p.value_json,'$'), e.name) title"
        )
        + """
 JOIN artifacts a ON a.run_id=r.id
 LEFT JOIN parameters p ON p.run_id=r.id AND p.name='model'
 AND p.value_json IN ('"tree"','"logistic"','"decision-tree"','"sgd"')
 WHERE r.status='COMPLETED' AND a.name IN ("""
        + ",".join("?" for _ in FITTED_ARTIFACTS)
        + ")",
        "artifacts.digest, runs.status, parameters.model",
        "#/models?run_id=",
    ),
    "studio": (
        RUN_SQL + " JOIN run_logs l ON l.run_id=r.id AND l.event_id='studio.claim'",
        "studio.claim, runs.status",
        "#/runs/",
    ),
    "lab": (
        RUN_SQL + " JOIN run_logs l ON l.run_id=r.id AND l.event_id='llm.claim'",
        "llm.claim, runs.status",
        "#/runs/",
    ),
}


def rows(db, kind, where="", values=()):
    sql = SOURCES[kind][0]
    return db.execute(
        "SELECT * FROM (" + sql + ") AS source " + where,
        (*((tuple(FITTED_ARTIFACTS)) if kind == "model" else ()), *values),
    )


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def workspace_key(service):
    path = service.database.path
    stat = path.stat()
    return fingerprint([str(path.resolve()).casefold(), stat.st_dev, stat.st_ino])


def cite(key, kind, identity, title, detail, field, href, values, digest=None):
    rev = fingerprint([kind, identity, field, title, detail, values, digest])
    return Evidence(
        id=identity,
        kind=kind,
        title=title,
        detail=detail,
        field=field,
        href=href,
        revision=rev,
        workspace=key,
        citation=f"{key}.{kind}.{identity}.{rev}",
        digest=digest,
    )


def metadata(key, kind, row):
    _, field, link = SOURCES[kind]
    return cite(
        key,
        kind,
        row["id"],
        row["title"],
        row["detail"],
        field,
        link + row["id"],
        dict(row),
        row["digest"],
    )


def summary(key, db, identity):
    if identity == "datasets":
        n = db.execute("SELECT count(*) FROM datasets").fetchone()[0]
        return cite(
            key,
            "summary",
            identity,
            "Datasets",
            f"{n} recorded datasets",
            "count(datasets.id)",
            "#/datasets",
            n,
        )
    if identity in ("artifacts", "experiments", "running", "failed"):
        table = identity if identity in ("artifacts", "experiments") else "runs"
        condition = " WHERE status=?" if table == "runs" else ""
        args = (identity.upper(),) if condition else ()
        count = db.execute("SELECT count(*) FROM " + table + condition, args).fetchone()[0]
        return cite(
            key,
            "summary",
            identity,
            identity.title(),
            f"{count} recorded {identity}" + (" runs" if condition else ""),
            f"count({table})" + condition,
            "#/experiments"
            if table == "experiments"
            else "#/runs" + ("?status=" + identity.upper() if condition else ""),
            count,
        )
    if identity != "completed":
        raise HTTPException(404, "Unknown aggregate.")
    n, k = db.execute(
        "SELECT count(*),count(*) FILTER (WHERE status='COMPLETED') FROM runs"
    ).fetchone()
    return cite(
        key,
        "summary",
        identity,
        "Completed runs",
        f"{k} of {n} recorded runs completed",
        "count(runs.id), runs.status = COMPLETED",
        "#/runs?status=COMPLETED",
        [k, n],
    )


def analysis(service, key, kind, identity):
    if kind == "capability":
        model = inspect_model(service, identity, next(iter(FITTED_ARTIFACTS)))
        state = model["capabilities"]["inference"]["state"]
        return cite(
            key,
            kind,
            identity,
            model["label"],
            "Interactive inference · " + state,
            "capabilities.inference",
            "#/models?run_id=" + identity,
            model["capabilities"]["inference"],
            model["artifact"]["digest"],
        )
    left, right = identity.split("-")
    if left == right:
        raise HTTPException(422, "Select two different runs.")
    pair = [
        service.run(i, artifact_names=("train.py", "reproduce.py", "manifest.json", "split.json"))
        for i in (left, right)
    ]
    report = compare(*pair, service.read_artifact)
    eligible = report["comparable"]
    message = (
        "Comparable validation evidence"
        if eligible
        else "Incompatible · " + " ".join(report["reasons"])
    )
    if kind != "pair":
        metric, direction = kind.rsplit("-", 1)
        if metric not in METRICS or direction not in ("min", "max") or not eligible:
            raise HTTPException(409, "Comparison no longer eligible.")
        a, b = [run["metrics"][metric] for run in pair]
        winner = "Tie" if a == b else (left if (a > b) == (direction == "max") else right)
        message = (
            f"{metric} ({direction}) · {a!r} vs {b!r} · {winner}. Only these two validation runs."
        )
    return cite(
        key,
        kind,
        identity,
        "Validation comparison",
        message,
        "comparison.comparable, reasons, " + kind,
        f"#/compare?left={left}&right={right}",
        [report, [r["artifacts"] for r in pair]],
    )


def reopen(service, citation):
    parts = citation.split(".")
    key = workspace_key(service)
    if len(parts) != 4 or parts[0] != key:
        raise HTTPException(404, "Unknown evidence.")
    _, kind, identity, rev = parts
    try:
        with service.database.connect(read_only=True) as db:
            if kind == "summary":
                item = summary(key, db, identity)
            elif kind in SOURCES and re.fullmatch("[a-f0-9]{32}", identity):
                row = rows(db, kind, "WHERE id=?", (identity,)).fetchone()
                if not row:
                    raise HTTPException(404, "Evidence no longer available.")
                item = metadata(key, kind, row)
            elif (kind == "capability" and re.fullmatch("[a-f0-9]{32}", identity)) or (
                re.fullmatch(r"pair|validation_(accuracy|f1_macro)-(min|max)", kind)
                and re.fullmatch("[a-f0-9]{32}-[a-f0-9]{32}", identity)
            ):
                item = analysis(service, key, kind, identity)
            else:
                raise HTTPException(404, "Unknown evidence.")
    except WorkspaceError as error:
        raise HTTPException(409, "Evidence cannot be verified.") from error
    if item.revision != rev:
        raise HTTPException(409, "Evidence changed. Repeat the question.")
    return item


LISTS = {
    "which runs failed": ("run", "FAILED"),
    "what failed": ("run", "FAILED"),
    "which runs used this dataset": ("run", None),
    "which completed runs used this dataset": ("run", "COMPLETED"),
    "which runs are running": ("run", "RUNNING"),
    "which runs completed": ("run", "COMPLETED"),
    "show training runs": ("studio", None),
    "show laboratory experiments": ("lab", None),
    "which models are registered": ("model", None),
    "show dataset versions": ("dataset", None),
    "show experiments": ("experiment", None),
}


def answer(service, query):
    q = " ".join(query.q.casefold().rstrip("?").split())
    key = workspace_key(service)
    scoped = query.dataset or query.experiment or query.status or query.kind != "all"
    clarify = Answer(state="ambiguous", message="Choose a compatible scope or clear the filters.")
    if q in ("which model is best", "which model is better", "best model"):
        return Answer(
            state="ambiguous",
            message="Select two comparable runs, a validation metric and a direction. "
            "A recorded score cannot establish overall superiority.",
        )
    rank = re.fullmatch(r"rank by (validation_accuracy|validation_f1_macro) (min|max)", q)
    if q in ("can these runs be compared", "does this model support inference") or rank:
        kind = "capability" if "inference" in q else "pair" if not rank else "-".join(rank.groups())
        if (
            scoped
            or len(set(query.runs)) != (1 if kind == "capability" else 2)
            or len(query.runs) != len(set(query.runs))
        ):
            return Answer(
                state="ambiguous",
                message="Choose the required run identities and clear other filters.",
            )
        try:
            identity = "-".join(query.runs)
            item = analysis(service, key, "pair" if rank else kind, identity)
            if item.detail.startswith("Incompatible"):
                return Answer(state="incompatible", message=item.detail, items=[item])
            if rank:
                item = analysis(service, key, kind, identity)
            return Answer(state="answered", message=item.detail, items=[item])
        except (WorkspaceError, ValueError, HTTPException):
            return Answer(
                state="unavailable", message="Required evidence is missing or cannot be verified."
            )
    if query.runs:
        return clarify
    with service.database.connect(read_only=True) as db:
        db.execute("BEGIN")
        totals = {
            "how many runs completed": "completed",
            "how many datasets do i have": "datasets",
            "how many runs failed": "failed",
            "how many runs are running": "running",
            "how many artifacts": "artifacts",
            "how many experiments": "experiments",
            "how many datasets": "datasets",
            "how many experiments do i have": "experiments",
            "how many artifacts do i have": "artifacts",
            "how many runs": "completed",
        }
        if q in totals:
            if scoped:
                return clarify
            item = summary(key, db, totals[q])
            return Answer(state="answered", message=item.detail, items=[item])
        named = re.fullmatch(
            r"which (completed )?runs used (.{1,200}) dataset version (\d{1,6})", q
        )
        if named:
            if scoped or int(named[3]) < 1:
                return clarify
            names = db.execute(
                "SELECT id FROM datasets WHERE name=? COLLATE NOCASE LIMIT 2", (named[2],)
            ).fetchall()
            if len(names) > 1:
                return Answer(
                    state="ambiguous", message="Multiple datasets match. Select a snapshot."
                )
            versions = (
                names
                and db.execute(
                    "SELECT id FROM dataset_versions WHERE dataset_id=? LIMIT 2", (names[0][0],)
                ).fetchall()
            )
            if len(versions) > 1:
                return Answer(
                    state="ambiguous",
                    message="Select a snapshot by ID. Versions have no recorded sequence number.",
                )
            version = versions[0] if versions and int(named[3]) == 1 else None
            if not version:
                return Answer(state="unavailable", message="No matching dataset version was found.")
            query = query.model_copy(update={"dataset": version[0]})
            q = "which " + (named[1] or "") + "runs used this dataset"
        if q not in LISTS:
            return Answer(
                state="unsupported",
                message="This question is outside the supported patterns. "
                "Try a suggestion or search for keywords.",
            )
        kind, status = LISTS[q]
        if (
            ("this dataset" in q and not query.dataset)
            or query.kind not in ("all", kind)
            or (status and query.status and status != query.status)
        ):
            return clarify
        filters = {
            k: v
            for k, v in (
                ("dataset", query.dataset),
                ("experiment", query.experiment),
                ("status", status or query.status),
            )
            if v
        }
        where = " AND ".join(k + "=?" for k in filters) or "1"
        result = rows(
            db,
            kind,
            "WHERE " + where + " ORDER BY id LIMIT ? OFFSET ?",
            (*filters.values(), query.limit + 1, query.offset),
        ).fetchall()
        if not result:
            return Answer(
                state="insufficient_evidence", message="No matching records in this selection."
            )
        return Answer(
            state="answered",
            message="Matching recorded evidence",
            items=[metadata(key, kind, r) for r in result[: query.limit]],
            more=len(result) > query.limit,
        )


def mount_intelligence(app, service, studio):
    @app.post("/api/v1/intelligence/query", openapi_extra=REQUEST_SCHEMA)
    def query(value: RequestQuery, response: Response) -> Answer:
        response.headers["Cache-Control"] = "no-store"
        return answer(service, value)

    @app.get("/api/v1/intelligence/evidence/{citation}")
    def evidence(citation: str, response: Response) -> Evidence:
        from ml_workspace.intelligence_packets import open_citation

        response.headers["Cache-Control"] = "no-store"
        return open_citation(
            service,
            app.state.intelligence,
            citation,
            getattr(app.state, "intelligence_authorize", None),
        )
