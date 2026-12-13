"""Read-only bridge to the existing evidence and citation authority."""

import hashlib
import json

from ml_workspace.intelligence import SOURCES, metadata, reopen, rows, workspace_key
from ml_workspace.vector_index import Record
from ml_workspace.vector_relationships import Edge


class EvidenceSource:
    """A disposable revision session over one authoritative workspace.

    A deterministic digest lets a new read-only session validate a checkpoint
    after restart. SQLite data_version detects a write after this opening
    scan. Reopen the source to qualify a new snapshot after a change.
    """

    def __init__(self, service, connection, kinds):
        self.service = service
        self.connection = connection
        self.workspace = workspace_key(service)
        self.kinds = tuple(sorted(set(kinds)))
        if not self.kinds or not set(self.kinds) <= SOURCES.keys():
            raise ValueError("Unsupported evidence projection.")
        self.version = self._version()
        digest = hashlib.sha256()
        for kind in self.kinds:
            digest.update(kind.encode() + b"\0")
            for row in rows(self.connection, kind, "ORDER BY id,digest"):
                digest.update(json.dumps(tuple(row), separators=(",", ":")).encode() + b"\n")
        self.snapshot = digest.hexdigest()
        self.revision()

    def _version(self):
        if workspace_key(self.service) != self.workspace:
            raise ValueError("Authoritative workspace identity changed.")
        return self.connection.execute("PRAGMA data_version").fetchone()[0]

    def revision(self):
        if self._version() != self.version:
            raise ValueError("Authoritative source revision changed.")
        return self.snapshot

    def records(self):
        # A separate connection keeps the revision watch out of a long read
        # transaction. The caller checks the watch before each checkpoint.
        with self.service.database.connect(read_only=True) as db:
            for kind in self.kinds:
                for row in rows(db, kind, "ORDER BY id,digest"):
                    yield self._record(kind, row)

    def _record(self, kind, row):
        return Record(
            metadata(self.workspace, kind, row), row["dataset"], row["experiment"], row["status"]
        )

    def reopen(self, evidence):
        return reopen(self.service, evidence.citation)

    def navigation(self, evidence):
        """Resolve recorded navigation links. Membership confers no evaluation claim."""
        if evidence.workspace != self.workspace or evidence.kind not in {"run", "model"}:
            return
        with self.service.database.connect(read_only=True) as db:
            source = next(
                (
                    row
                    for row in rows(db, evidence.kind, "WHERE id=?", (evidence.id,))
                    if self._record(evidence.kind, row).evidence == evidence
                ),
                None,
            )
            if source is None:
                return
            for kind, identity in (
                ("dataset", source["dataset"]),
                ("experiment", source["experiment"]),
            ):
                target = rows(db, kind, "WHERE id=?", (identity,)).fetchone()
                if target is not None:
                    yield Edge(evidence, self._record(kind, target).evidence, f"{kind}-membership")
