"""Read-only production-safe adapters for the internal retrieval package."""

import hashlib
from contextlib import contextmanager
from copy import copy
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException

from ml_workspace.intelligence import (
    SOURCES,
    Answer,
    answer,
    fingerprint,
    metadata,
    reopen,
    rows,
    workspace_key,
)
from ml_workspace.retrieval import Resolved, Route, SourceChanged, VerifiedLink
from ml_workspace.scientific_explanations import QUERIES, reopen_scientific, scientific_answer
from ml_workspace.vector_relationships import Edge


class _BoundedReads:
    def __init__(self, database, stopped):
        self.database = database
        self.path = database.path
        self.stopped = stopped

    @contextmanager
    def connect(self, *, read_only=True):
        with self.database.connect(read_only=True) as db:
            db.execute("PRAGMA busy_timeout=100")
            db.set_progress_handler(lambda: int(self.stopped()), 1000)
            yield db


class WorkspaceRetrieval:
    """Request-local source, scoped to one workspace and one revision watch."""

    def __init__(self, service, lexical, db, *, authorize, durable_trace):
        self.service = service
        self.lexical = lexical
        self.db = db
        self.workspace = workspace_key(service)
        self.authorize = authorize
        self.stopped = lambda: False
        self.version = self.db.execute("PRAGMA data_version").fetchone()[0]
        self.session = self._digest() if durable_trace else uuid4().hex
        self.metadata = {}
        self.reader = copy(service)
        self.reader.database = _BoundedReads(service.database, lambda: self.stopped())
        self.durable_trace = durable_trace

    def _digest(self):
        # Strong restart identity for optional local replay. WAL mode would
        # require a consistent DB+WAL snapshot and remains unsupported.
        if self.db.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
            raise ValueError("Durable trace requires a rollback-journal workspace.")
        deadline = monotonic() + 5
        with self.service.database.path.open("rb") as handle:
            digest = hashlib.sha256()
            count = 0
            while block := handle.read(1024 * 1024):
                count += len(block)
                if count > 64 * 1024 * 1024 or monotonic() > deadline:
                    raise ValueError("Durable trace snapshot exceeds the I/O budget.")
                digest.update(block)
        if self.db.execute("PRAGMA data_version").fetchone()[0] != self.version:
            raise ValueError("Authority changed during durable trace snapshot.")
        return digest.hexdigest()

    def revision(self):
        version = self.db.execute("PRAGMA data_version").fetchone()[0]
        if workspace_key(self.service) != self.workspace or version != self.version:
            raise SourceChanged("Workspace changed. Open a fresh retrieval session.")
        return fingerprint([self.workspace, self.session])

    def begin_request(self, stopped):
        self.stopped = stopped
        self.metadata.clear()

    @staticmethod
    def _filters(query):
        return tuple(
            (field, value)
            for field in ("dataset", "experiment", "status")
            if (value := getattr(query, field)) is not None
        )

    def _row(self, evidence):
        if evidence.citation not in self.metadata:
            self.metadata[evidence.citation] = next(
                (
                    row
                    for row in rows(self.db, evidence.kind, "WHERE id=? LIMIT 16", (evidence.id,))
                    if metadata(self.workspace, evidence.kind, row) == evidence
                ),
                None,
            )
        return self.metadata[evidence.citation]

    def eligible(self, evidence, query, identities):
        if (
            evidence.workspace != self.workspace
            or identities
            and (evidence.kind, evidence.id) not in identities
            or (
                self.authorize is not None
                and (evidence.kind not in SOURCES or not self.authorize(evidence))
            )
        ):
            return False
        filters = self._filters(query)
        if query.kind != "all" and evidence.kind != query.kind:
            return False
        if not filters:
            return True
        if evidence.kind not in SOURCES:
            return False
        row = self._row(evidence)
        return row is not None and all(row[key] == value for key, value in filters)

    def resolve(self, entity, query):
        if query.kind not in ("all", entity.kind):
            return Resolved("missing")
        clause = "id=?" if entity.exact_id else "title=? COLLATE NOCASE"
        filters = self._filters(query)
        where = " AND ".join((clause, *(f"{field}=?" for field, _ in filters)))
        offset = 0 if entity.exact_id else query.offset
        page_size = 2 if entity.exact_id else query.limit
        # Restricted callers page over eligible identities. A SQL offset over
        # hidden rows would expose their existence through the page boundaries.
        sql_offset = offset if self.authorize is None else 0
        scan_limit = max(2, page_size) + 1 if self.authorize is None else 110001
        candidates = rows(
            self.db,
            entity.kind,
            "WHERE " + where + " ORDER BY id,digest LIMIT ? OFFSET ?",
            (
                entity.exact_id or entity.name,
                *(value for _, value in filters),
                scan_limit,
                sql_offset,
            ),
        )
        matches = []
        for n, row in enumerate(candidates):
            if self.stopped() or n == 110000:
                raise TimeoutError("Exact-name lookup exceeded its bounded scan.")
            evidence = metadata(self.workspace, entity.kind, row)
            if self.eligible(evidence, query, ()):
                if sql_offset < offset:
                    sql_offset += 1
                    continue
                matches.append(evidence)
                if len(matches) > page_size:
                    break
        if len(matches) > 1 or offset:
            return Resolved("ambiguous", tuple(matches[:page_size]), len(matches) > page_size)
        return Resolved("resolved", tuple(matches)) if matches else Resolved("missing")

    def reopen(self, evidence):
        if evidence.kind == "scientific":
            return self.scientific_citation(evidence.citation)
        try:
            return reopen(self.reader, evidence.citation)
        except HTTPException as error:
            if error.status_code in (404, 409):
                return None
            raise

    def scientific_citation(self, citation):
        if self.authorize is not None:
            return None
        return reopen_scientific(self.reader, self.workspace, citation)

    def structured(self, query, stop):
        self.stopped = stop
        text = " ".join(query.q.casefold().rstrip("?").split())
        topic = QUERIES.get(text)
        if topic and self.authorize is not None:
            return Answer(state="unavailable", message="Scientific evidence is unavailable.")
        if topic and len(query.runs) != (1 if topic == "permutation" else 2):
            return Answer(state="ambiguous", message="Choose the required exact run IDs.")
        if (
            topic
            and query.kind == "all"
            and not self._filters(query)
            and len(query.runs) == len(set(query.runs)) == (1 if topic == "permutation" else 2)
        ):
            result = scientific_answer(self.reader, self.workspace, topic, tuple(query.runs))
            if result.items or topic != "compare":
                return result
        return answer(self.reader, query)

    def discover(self, mode, query, identities, stop):
        self.stopped = stop
        if mode != "lexical":
            return Route("unavailable")
        state, response = self.lexical.lookup(
            query,
            identity=identities[0] if identities else None,
            stopped=stop,
            lock_timeout=0,
        )
        return Route(state, tuple(response.items), more=response.more)

    def navigation(self, evidence):
        if evidence.workspace != self.workspace or evidence.kind not in ("run", "model"):
            return
        origin = self._row(evidence)
        if origin is not None:
            for kind in ("dataset", "experiment"):
                target = rows(self.db, kind, "WHERE id=?", (origin[kind],)).fetchone()
                if target is not None:
                    yield Edge(
                        evidence, metadata(self.workspace, kind, target), f"{kind}-membership"
                    )

    def verify_navigation(self, edge):
        if edge not in self.navigation(edge.source):
            return None
        return VerifiedLink(
            edge.source.citation,
            edge.target.citation,
            edge.kind,
            "workspace-metadata-membership-v1",
            edge.source.citation,
        )


@contextmanager
def workspace_retrieval(service, lexical, *, authorize=None, durable_trace=False):
    """An optional source filter withholds aggregates and other derived evidence.

    Derived citations may summarize rows that a source-level predicate cannot
    authorize individually. Full-workspace callers use the default.
    """
    if lexical.service is not service:
        raise ValueError("Lexical index belongs to another service.")
    with service.database.connect(read_only=True) as db:
        db.execute("PRAGMA busy_timeout=100")
        authority = WorkspaceRetrieval(
            service, lexical, db, authorize=authorize, durable_trace=durable_trace
        )
        db.set_progress_handler(lambda: int(authority.stopped()), 1000)
        yield authority
