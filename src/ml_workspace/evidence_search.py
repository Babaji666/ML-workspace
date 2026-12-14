"""One disposable SQLite cache per app. All returned fields come from the source snapshot."""

import re
import sqlite3
import threading
import time
from contextlib import closing
from typing import Literal

from pydantic import BaseModel

from ml_workspace.intelligence import (
    REQUEST_SCHEMA,
    SOURCES,
    Answer,
    RequestQuery,
    metadata,
    workspace_key,
)
from ml_workspace.model_registry import FITTED_ARTIFACTS


def index_projection(kind):
    """Project search aliases separately from revision-bound citation metadata."""
    sql = SOURCES[kind][0]
    if kind not in ("run", "model"):
        return f"SELECT source.*, '' AS aliases FROM ({sql}) AS source"
    return f"""SELECT source.*, CASE p.value_json
        WHEN '"sgd"' THEN 'sgd classifier log loss'
        WHEN '"tree"' THEN 'tree decision tree'
        WHEN '"decision-tree"' THEN 'decision tree'
        WHEN '"logistic"' THEN 'logistic regression'
        ELSE '' END AS aliases
        FROM ({sql}) AS source
        LEFT JOIN parameters p ON p.run_id=source.id AND p.name='model'"""


class Status(BaseModel):
    lexical: bool
    structured: bool = True
    generated: bool = False
    semantic: bool = False
    state: Literal["unsupported", "paused", "current", "pending", "recovering"]
    version: int = 1


def available():
    with closing(sqlite3.connect(":memory:")) as db:
        try:
            db.execute("CREATE VIRTUAL TABLE probe USING fts5(text)")
            return True
        except sqlite3.Error:
            return False


class Index:
    def __init__(self, service, busy):
        self.service = service
        self.busy = busy
        self.supported = available()
        self.lock = threading.Lock()
        self.db = None
        self.stamp = None
        self.failed = False

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None
        self.stamp = None

    def open(self):
        # An empty filename requests a private, delete-on-close temporary database.
        self.db = db = sqlite3.connect("", uri=True, check_same_thread=False, timeout=0.25)
        db.row_factory = sqlite3.Row
        db.executescript("""
            PRAGMA page_size=4096;
            PRAGMA max_page_count=49152;
            PRAGMA cache_size=-8192;
            PRAGMA temp_store=FILE;
            PRAGMA user_version=1;
            CREATE TABLE docs(kind TEXT,id TEXT,title TEXT,detail TEXT,dataset TEXT,
                experiment TEXT,status TEXT,digest TEXT,aliases TEXT,PRIMARY KEY(kind,id));
            CREATE INDEX scope ON docs(dataset,experiment,status);
            CREATE INDEX by_text ON docs(title,
                CASE WHEN aliases='' THEN detail ELSE detail || ' ' || aliases END);
            CREATE TABLE content(title TEXT,detail TEXT,UNIQUE(title,detail));
            CREATE VIRTUAL TABLE terms USING fts5(title,detail,content='content');
            CREATE TRIGGER removed AFTER DELETE ON content BEGIN
              INSERT INTO terms(terms,rowid,title,detail)
              VALUES('delete',old.rowid,old.title,old.detail);
            END;
            CREATE TRIGGER added AFTER INSERT ON content BEGIN
              INSERT INTO terms(rowid,title,detail) VALUES(new.rowid,new.title,new.detail);
            END;
            CREATE TEMP TABLE incoming AS SELECT * FROM docs LIMIT 0;
            PRAGMA temp.max_page_count=16384;
        """)
        db.execute(
            "ATTACH DATABASE ? AS origin", (self.service.database.path.as_uri() + "?mode=ro",)
        )

    def status(self):
        if not self.supported:
            return Status(lexical=False, state="unsupported")
        with self.lock:
            if self.busy():
                return Status(lexical=True, state="paused")
            if self.failed:
                return Status(lexical=True, state="recovering")
            try:
                fresh = self.db is not None and self.stamp == self.version()
            except (sqlite3.Error, OSError):
                fresh = False
            return Status(lexical=True, state="current" if fresh else "pending")

    def version(self):
        return workspace_key(self.service), self.db.execute(
            "PRAGMA origin.data_version"
        ).fetchone()[0]

    def update(self, db):
        # Compare exact projected tuples (including nullable fields) rather than
        # approximating revision with a timestamp. Only changed documents touch FTS.
        for kind in SOURCES:
            sql = index_projection(kind)
            if self.busy():
                raise sqlite3.OperationalError("paused")
            # First publication has no old rows to compare or stage.
            target = "incoming" if self.stamp else "docs"
            if self.stamp:
                db.execute("DELETE FROM incoming")
            db.execute(
                "INSERT INTO " + target + " SELECT ?,* FROM (" + sql + ") LIMIT 110001",
                (kind, *tuple(FITTED_ARTIFACTS)) if kind == "model" else (kind,),
            )
            n, size = db.execute(
                "SELECT count(*),sum(length(title)+length(detail)+length(aliases)) FROM "
                + target
                + " WHERE kind=?",
                (kind,),
            ).fetchone()
            if n > 110000 or (size or 0) > 24000000:
                raise sqlite3.DataError("projection limit")
            if not self.stamp:
                continue
            db.execute(
                """DELETE FROM docs WHERE kind=? AND id IN
                (SELECT id FROM (SELECT * FROM docs WHERE kind=? EXCEPT SELECT * FROM incoming))""",
                (kind, kind),
            )
            db.execute("""INSERT INTO docs SELECT * FROM incoming i WHERE NOT EXISTS
                (SELECT 1 FROM docs d WHERE d.kind=i.kind AND d.id=i.id)""")
        db.execute("DELETE FROM incoming")
        # Keep a single posting per distinct text, retaining all source identities.
        if self.stamp:
            db.execute("""DELETE FROM content WHERE NOT EXISTS
                (SELECT 1 FROM docs d WHERE d.title=content.title
                    AND (CASE WHEN d.aliases='' THEN d.detail ELSE d.detail || ' ' || d.aliases END)
                    =content.detail)""")
        db.execute("""INSERT OR IGNORE INTO content SELECT DISTINCT title,
            CASE WHEN aliases='' THEN detail ELSE detail || ' ' || aliases END FROM docs""")

    def search(self, query):
        return self.lookup(query)[1]

    def lookup(self, query, *, identity=None, stopped=lambda: False, lock_timeout=0.5):
        """Internal lookup with a machine-readable outcome and optional exact identity."""
        tokens = re.findall(r"[^\W_]+", query.q)
        if not tokens or len(tokens) > 24 or query.runs:
            return "unsupported", Answer(state="unsupported", message="Search with 1–24 words.")
        if not self.supported:
            return "unavailable", Answer(
                state="unavailable", message="SQLite FTS5 unavailable. Use Ask instead."
            )
        if not self.lock.acquire(timeout=lock_timeout):
            return "busy", Answer(state="unavailable", message="Search is busy. Retry shortly.")
        deadline = time.monotonic() + 5
        try:
            if self.busy():
                return "busy", Answer(state="unavailable", message="Search paused during training.")
            if stopped():
                return "timeout", Answer(state="unavailable", message="Search deadline reached.")
            if self.stamp and self.stamp[0] != workspace_key(self.service):
                self.close()
            if self.db is None:
                self.open()
            db = self.db
            db.set_progress_handler(
                lambda: int(self.busy() or stopped() or time.monotonic() > deadline), 10000
            )
            with db:
                db.execute("BEGIN")
                db.execute("SELECT id FROM origin.datasets LIMIT 1").fetchone()
                stamp = self.version()
                if stamp != self.stamp:
                    self.update(db)
                result = self.retrieve(db, query, tokens, stamp[0], identity=identity)
            db.set_progress_handler(None, 0)
            if stamp != self.version():
                raise sqlite3.DataError("changed")
            self.stamp = stamp
            self.failed = False
            return ("matches" if result.items else "no-match"), result
        except (sqlite3.Error, OSError) as exc:
            self.close()
            self.failed = True
            state = "unavailable"
            if isinstance(exc, sqlite3.DataError) and str(exc) in {"changed", "stale evidence"}:
                state = "stale"
            elif stopped() or time.monotonic() > deadline:
                state = "timeout"
            elif self.busy():
                state = "busy"
            return state, Answer(
                state="unavailable",
                message="Index interrupted or changed. Retry to rebuild from local records.",
            )
        finally:
            self.lock.release()

    def retrieve(self, db, query, tokens, key, *, identity=None):
        clauses = ["terms MATCH ?"]
        params = [" AND ".join('"' + t + '"' for t in tokens)]
        if identity:
            clauses.append("d.kind=? AND d.id=?")
            params.extend(identity)
        for column in ("kind", "dataset", "experiment", "status"):
            value = getattr(query, column)
            if value and value != "all":
                clauses.append("d." + column + "=?")
                params.append(value)
        matches = db.execute(
            """SELECT d.* FROM terms JOIN content c ON c.rowid=terms.rowid
                JOIN docs d ON d.title=c.title
                  AND (CASE WHEN d.aliases='' THEN d.detail ELSE d.detail || ' ' || d.aliases END)
                  =c.detail WHERE """
            + " AND ".join(clauses)
            + " ORDER BY bm25(terms,4,1),d.kind,d.id LIMIT ? OFFSET ?",
            (*params, query.limit + 1, query.offset),
        ).fetchall()
        live = {}
        for kind in {r["kind"] for r in matches}:
            ids = [r["id"] for r in matches if r["kind"] == kind]
            sql = index_projection(kind)
            params = tuple(FITTED_ARTIFACTS) if kind == "model" else ()
            for row in db.execute(
                "SELECT * FROM (" + sql + ") WHERE id IN (" + ",".join("?" for _ in ids) + ")",
                (*params, *ids),
            ):
                live[kind, row["id"]] = row
        hits = []
        for r in matches:
            source = live.get((r["kind"], r["id"]))
            if source is None or tuple(source) != tuple(r)[1:]:
                raise sqlite3.DataError("stale evidence")
            canonical = dict(source)
            del canonical["aliases"]
            hits.append(metadata(key, r["kind"], canonical))
        return Answer(
            state="matches" if hits else "insufficient_evidence",
            message="Ranked by keyword relevance"
            if hits
            else "No matching records. Try fewer words or clear filters.",
            items=hits[: query.limit],
            more=len(hits) > query.limit,
        )


def mount_search(app, service, studio):
    from fastapi import Response

    index = app.state.intelligence = Index(service, lambda: studio.active is not None)

    @app.get("/api/v1/intelligence/capabilities")
    @app.get("/api/v1/intelligence/index/status")
    def status(response: Response) -> Status:
        response.headers["Cache-Control"] = "no-store"
        return index.status()

    @app.post("/api/v1/intelligence/search", openapi_extra=REQUEST_SCHEMA)
    def search(value: RequestQuery, response: Response) -> Answer:
        response.headers["Cache-Control"] = "no-store"
        return index.search(value)
