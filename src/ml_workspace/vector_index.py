"""Internal exact vector qualification store. No API mounts or model loader."""

from __future__ import annotations

import hashlib
import heapq
import math
import re
import sqlite3
import struct
import zlib
from collections.abc import Callable, Iterable, Sequence
from contextlib import closing
from dataclasses import asdict, dataclass
from functools import lru_cache
from itertools import groupby, islice
from pathlib import Path
from typing import Protocol

from ml_workspace.intelligence import Evidence, fingerprint
from ml_workspace.workspace_lock import serve_lock

DIMENSIONS = 384
TOKEN_LIMIT = 128
DISK_LIMIT = 512 * 1024**2
FORMAT = 1
PAGE = 16384
VECTOR = struct.Struct("<384f")
MAX_EVIDENCE_BYTES = 96 * 1024


@dataclass(frozen=True)
class BackendIdentity:
    model: str
    tokenizer: str
    rendering: str
    pooling: str
    normalization: str
    preprocessing: str
    precision: str
    chunk_policy: str


@dataclass(frozen=True)
class EmbeddingInput:
    key: bytes
    text: str


class Backend(Protocol):
    identity: BackendIdentity

    def count(self, text: str) -> int:
        """Count the complete encoder input, including prefixes and special tokens."""
        ...

    def embed(self, batch: Sequence[EmbeddingInput]) -> Sequence[tuple[bytes, Sequence[float]]]:
        """Return one vector per requested key, with explicit response identities."""
        ...


@dataclass(frozen=True)
class Scope:
    kind: str | None = None
    dataset: str | None = None
    experiment: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class Record:
    evidence: Evidence
    dataset: str | None = None
    experiment: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class Hit:
    evidence: Evidence
    score: float
    field: str


@dataclass
class BuildStats:
    computed: int = 0
    reused: int = 0
    resumed: int = 0
    batches: int = 0
    peak_file_bytes: int = 0


def chunks(backend: Backend, text: str) -> list[str]:
    if len(text.encode("utf-8")) > 8192:
        raise ValueError("Oversized evidence field.")
    if not text.strip():
        return []
    if backend.count(text) <= TOKEN_LIMIT:
        return [text]
    words = list(re.finditer(r"\S+", text))
    out = []
    left = 0
    while left < len(words):
        if len(out) >= 64:
            raise ValueError("Evidence field would create too many chunks.")
        # Search for a fitting whitespace boundary. Always verify the
        # rendered token count. Token counts need not be monotone.
        low, high = left + 1, len(words)
        stop = left
        while low <= high:
            middle = (low + high) // 2
            part = text[words[left].start() : words[middle - 1].end()]
            if backend.count(part) <= TOKEN_LIMIT:
                stop = middle
                low = middle + 1
            else:
                high = middle - 1
        if stop == left:
            raise ValueError("Oversized token span cannot be split safely.")
        out.append(text[words[left].start() : words[stop - 1].end()])
        left = stop
    return out


def pack(values):
    if len(values) != DIMENSIONS or not all(math.isfinite(v) for v in values):
        raise ValueError("Invalid vector dimensions or values.")
    squared = sum(v * v for v in values)
    if not math.isclose(squared, 1.0, abs_tol=2e-4):
        raise ValueError("Vector must be normalized.")
    return VECTOR.pack(*values)


def checksum(data):
    return hashlib.sha256(data).digest()


def unpack(data, expected):
    if len(data) != VECTOR.size or checksum(data) != expected:
        raise ValueError("Vector checksum mismatch.")
    values = VECTOR.unpack(data)
    if not math.isclose(sum(v * v for v in values), 1.0, abs_tol=2e-4):
        raise ValueError("Stored vector is nonfinite or has an invalid norm.")
    return values


def _never():
    return False


def _poll(cancelled):
    if cancelled():
        raise InterruptedError("Vector operation cancelled.")


class VectorIndex:
    def __init__(self, path: Path, workspace: str, backend: Backend, budget=DISK_LIMIT):
        if not 4 * PAGE <= budget <= DISK_LIMIT:
            raise ValueError("Invalid vector disk budget.")
        self.path = path.absolute()
        self.workspace = workspace
        self.backend = backend
        self.budget = budget
        # DELETE rollback journaling can copy the original database plus a
        # page number/checksum per page. Bound both together conservatively.
        self.pages = (budget - PAGE) // (2 * (PAGE + 8))

    def file_bytes(self):
        return sum(
            p.stat().st_size
            for p in self.path.parent.glob(self.path.name + "*")
            if p.name
            in {
                self.path.name,
                self.path.name + "-journal",
                self.path.name + "-wal",
                self.path.name + "-shm",
            }
        )

    def _open(self, write=False):
        options = {} if write else {"uri": True}
        location = self.path if write else self.path.as_uri() + "?mode=ro"
        db = sqlite3.connect(location, timeout=2, **options)
        try:
            if self.file_bytes() > self.budget:
                raise ValueError("Vector disk budget exceeded.")
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("PRAGMA cache_size=-8192")
            if write:
                db.execute(f"PRAGMA page_size={PAGE}")
                mode = db.execute("PRAGMA journal_mode").fetchone()[0]
                if mode != "delete" or db.execute("PRAGMA page_size").fetchone()[0] != PAGE:
                    raise ValueError("Unsupported sidecar page or journal format.")
                db.execute("PRAGMA synchronous=FULL")
                db.execute(f"PRAGMA max_page_count={self.pages}")
                if db.execute("PRAGMA page_count").fetchone()[0] > self.pages:
                    raise ValueError("Vector disk budget exceeded.")
            return db
        except BaseException:
            db.close()
            raise

    def _identity(self):
        return fingerprint(asdict(self.backend.identity))

    def _encoded(self, items):
        batch = [EmbeddingInput(key, text) for key, text in items]
        result = self.backend.embed(batch)
        if len(result) != len(batch):
            raise ValueError("Embedding response does not match requested keys.")
        keyed = dict(result)
        if keyed.keys() != {item.key for item in batch}:
            raise ValueError("Embedding response does not match requested keys.")
        return {key: pack(values) for key, values in keyed.items()}

    def _prepare(self, db):
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            db.executescript(
                """
                BEGIN IMMEDIATE;
                CREATE TABLE meta(slot TEXT PRIMARY KEY, workspace TEXT, revision TEXT,
                    backend TEXT, generation INTEGER, cursor INTEGER, prefix TEXT);
                CREATE TABLE vectors(id INTEGER PRIMARY KEY, key BLOB NOT NULL UNIQUE,
                    value BLOB NOT NULL, digest BLOB NOT NULL);
                CREATE TABLE parents(id INTEGER PRIMARY KEY, citation TEXT NOT NULL, backend TEXT,
                    kind TEXT, dataset TEXT, experiment TEXT, status TEXT, payload BLOB NOT NULL,
                    UNIQUE(citation,backend));
                CREATE TABLE chunks(parent INTEGER, ordinal INTEGER, field TEXT, vector INTEGER,
                    PRIMARY KEY(parent,ordinal)) WITHOUT ROWID;
                CREATE TABLE memberships(generation INTEGER, parent INTEGER,
                    PRIMARY KEY(generation,parent)) WITHOUT ROWID;
                PRAGMA user_version=1;
                COMMIT;
                """
            )
        elif version != FORMAT:
            raise ValueError("Incompatible vector sidecar.")

    def _entry(self, record: Record, identity):
        evidence = record.evidence
        if evidence.workspace != self.workspace:
            raise ValueError("Evidence workspace does not match vector workspace.")
        fields = []
        for field, text in (("title", evidence.title), ("detail", evidence.detail)):
            for part in chunks(self.backend, text):
                fields.append((field, part, fingerprint([identity, field, part])))
        return fields

    def build(
        self,
        records: Iterable[Evidence | Record],
        revision: Callable[[], str],
        *,
        batch_size=8,
        cancelled=_never,
        after_batch=None,
    ):
        if not 1 <= batch_size <= 16:
            raise ValueError("Batch limit must be in 1..16.")
        with serve_lock(self.path.parent, name=self.path.name + ".writer.lock"):
            return self._build(records, revision, batch_size, cancelled, after_batch)

    def _build(self, records, revision, batch_size, cancelled, after_batch):
        _poll(cancelled)
        identity = self._identity()
        current = revision()
        stats = BuildStats()
        with closing(self._open(write=True)) as db:
            self._prepare(db)
            with db:
                db.execute("BEGIN IMMEDIATE")
                old = db.execute(
                    "SELECT generation,workspace FROM meta WHERE slot='active'"
                ).fetchone()
                stage = db.execute("SELECT * FROM meta WHERE slot='stage'").fetchone()
                if (old and old[1] != self.workspace) or (stage and stage[1] != self.workspace):
                    raise ValueError("Vector sidecar belongs to another workspace.")
                wanted = (self.workspace, current, identity)
                if not stage or stage[1:4] != wanted:
                    db.execute("DELETE FROM meta WHERE slot='stage'")
                    db.execute(
                        "DELETE FROM memberships WHERE generation!=?", (old[0],) if old else (-1,)
                    )
                    generation = old[0] + 1 if old else 1
                    prefix = "start"
                    db.execute(
                        "INSERT INTO meta VALUES ('stage',?,?,?,?,0,?)",
                        (*wanted, generation, prefix),
                    )
                    cursor = 0
                else:
                    _, _, _, _, generation, cursor, prefix = stage
            it = iter(records)
            chain = "start"
            for item in islice(it, cursor):
                _poll(cancelled)
                record = item if isinstance(item, Record) else Record(item)
                chain = self._chain(chain, record)
                stats.resumed += 1
            if stats.resumed != cursor or chain != prefix:
                raise ValueError("Checkpoint source prefix does not match.")
            while group := list(islice(it, batch_size)):
                _poll(cancelled)
                group = [item if isinstance(item, Record) else Record(item) for item in group]
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    for record in group:
                        chain = self._chain(chain, record)
                    self._write(db, group, generation, identity, batch_size, stats, cancelled)
                    if revision() != current:
                        raise ValueError("Source revision changed during checkpoint.")
                    cursor += len(group)
                    db.execute(
                        "UPDATE meta SET cursor=?,prefix=? WHERE slot='stage'", (cursor, chain)
                    )
                    stats.peak_file_bytes = max(stats.peak_file_bytes, self.file_bytes())
                stats.batches += 1
                if after_batch is not None:
                    after_batch()
            _poll(cancelled)
            with db:
                db.execute("BEGIN IMMEDIATE")
                if revision() != current or self._identity() != identity:
                    raise ValueError("Source revision changed before publication.")
                db.execute("DELETE FROM meta WHERE slot='active'")
                db.execute("UPDATE meta SET slot='active' WHERE slot='stage'")
                db.execute("DELETE FROM memberships WHERE generation!=?", (generation,))
                db.execute("DELETE FROM parents WHERE id NOT IN (SELECT parent FROM memberships)")
                db.execute("DELETE FROM chunks WHERE parent NOT IN (SELECT id FROM parents)")
                db.execute("DELETE FROM vectors WHERE id NOT IN (SELECT vector FROM chunks)")
                stats.peak_file_bytes = max(stats.peak_file_bytes, self.file_bytes())
                _poll(cancelled)
                if revision() != current:
                    raise ValueError("Source revision changed during publication.")
        return stats

    @staticmethod
    def _chain(chain, record):
        return fingerprint(
            [chain, record.evidence.model_dump(), record.dataset, record.experiment, record.status]
        )

    def _write(self, db, group, generation, identity, batch_size, stats, cancelled):
        misses = {}
        pending_links = []
        for record in group:
            e = record.evidence
            payload = e.model_dump_json().encode()
            if len(payload) > MAX_EVIDENCE_BYTES:
                raise ValueError("Oversized evidence payload.")
            data = zlib.compress(payload, level=1)
            if e.workspace != self.workspace:
                raise ValueError("Evidence workspace does not match vector workspace.")
            stored = db.execute(
                "SELECT id,kind,dataset,experiment,status,payload FROM parents "
                "WHERE citation=? AND backend=?",
                (e.citation, identity),
            ).fetchone()
            parent_data = (e.kind, record.dataset, record.experiment, record.status, data)
            # Reuse canonical parent metadata across generations. A changed
            # backend needs different chunks even for the same citation.
            if stored:
                parent = stored[0]
                if stored[1:] != parent_data:
                    raise ValueError("Inconsistent data for the same citation.")
            else:
                parent = db.execute(
                    "INSERT INTO parents(citation,backend,kind,dataset,experiment,status,payload)"
                    " VALUES (?,?,?,?,?,?,?)",
                    (e.citation, identity, *parent_data),
                ).lastrowid
            db.execute("INSERT INTO memberships VALUES (?,?)", (generation, parent))
            for i, (field, text, key) in enumerate(self._entry(record, identity)):
                key = bytes.fromhex(key)
                if (
                    key in misses
                    or db.execute("SELECT 1 FROM vectors WHERE key=?", (key,)).fetchone()
                ):
                    stats.reused += 1
                else:
                    misses[key] = text
                pending_links.append((parent, i, field, key))
        pending = iter(misses.items())
        while batch := list(islice(pending, batch_size)):
            _poll(cancelled)
            vectors = self._encoded(batch)
            for key, _ in batch:
                value = vectors[key]
                db.execute(
                    "INSERT INTO vectors(key,value,digest) VALUES (?,?,?)",
                    (key, value, checksum(value)),
                )
                stats.computed += 1
        db.executemany(
            "INSERT OR IGNORE INTO chunks(parent,ordinal,field,vector) "
            "SELECT ?,?,?,id FROM vectors WHERE key=?",
            pending_links,
        )

    def search(
        self,
        text,
        revision,
        authorize,
        *,
        scope=Scope(),
        limit=10,
        cancelled=_never,
        revalidate=None,
    ):
        if not 1 <= limit <= 50:
            raise ValueError("Search limit must be in 1..50.")
        _poll(cancelled)
        if not self.path.exists():
            raise ValueError("Vector index is stale or unavailable.")
        current = revision()
        identity = self._identity()
        with closing(self._open()) as db:
            db.execute("BEGIN")
            if db.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
                raise ValueError("Incompatible vector sidecar.")
            active = db.execute(
                "SELECT workspace,revision,backend,generation FROM meta WHERE slot='active'"
            ).fetchone()
            if not active or active[:3] != (self.workspace, current, identity):
                raise ValueError("Vector index is stale or unavailable.")
            if (
                not text.strip()
                or len(text.encode("utf-8")) > 8192
                or not 0 < self.backend.count(text) <= TOKEN_LIMIT
            ):
                raise ValueError("Oversized or empty vector query.")
            query_key = bytes.fromhex(fingerprint([identity, "query", text]))
            vector = VECTOR.unpack(self._encoded([(query_key, text)])[query_key])
            params = [active[3]]
            where = ["m.generation=?"]
            for field, value in asdict(scope).items():
                if value is not None:
                    where.append(f"p.{field}=?")
                    params.append(value)
            rows = db.execute(
                "SELECT p.citation,p.payload,c.field,c.vector,v.value,v.digest FROM memberships m "
                "CROSS JOIN parents p ON p.id=m.parent CROSS JOIN chunks c ON c.parent=p.id "
                "LEFT JOIN vectors v ON v.id=c.vector WHERE "
                + " AND ".join(where)
                + " ORDER BY m.parent,c.ordinal",
                params,
            )
            best = heapq.nsmallest(
                limit,
                self._parents(rows, vector, authorize, cancelled),
                key=lambda hit: (-hit.score, hit.evidence.id, hit.evidence.citation),
            )
            if revision() != current or self._identity() != identity:
                raise ValueError("Vector index became stale during search.")
            for candidate in best:
                _poll(cancelled)
                if not authorize(candidate.evidence) or (
                    revalidate is not None and revalidate(candidate.evidence) != candidate.evidence
                ):
                    raise ValueError("Vector evidence changed or failed authorization.")
            if revision() != current:
                raise ValueError("Vector index became stale during citation validation.")
        return best

    def _parents(self, rows, query, authorize, cancelled):
        @lru_cache(maxsize=2048)
        def score_chunk(vector_id, data, digest):
            if data is None:
                raise ValueError("Vector checksum missing.")
            return math.sumprod(query, unpack(data, digest))

        for _, parent in groupby(rows, key=lambda row: row[0]):
            _poll(cancelled)
            winner = None
            for citation, payload, field, vector_id, data, digest in parent:
                if winner is None:
                    decoder = zlib.decompressobj()
                    decoded = decoder.decompress(payload, MAX_EVIDENCE_BYTES + 1)
                    if len(decoded) > MAX_EVIDENCE_BYTES or not decoder.eof or decoder.unused_data:
                        raise ValueError("Invalid or oversized stored evidence payload.")
                    evidence = Evidence.model_validate_json(decoded)
                    if evidence.workspace != self.workspace or evidence.citation != citation:
                        raise ValueError("Evidence identity does not match index.")
                    if not authorize(evidence):
                        break
                score = score_chunk(vector_id, data, digest)
                if winner is None or score > winner.score:
                    winner = Hit(evidence, score, field)
            if winner is not None:
                yield winner

    def reset(self):
        # Incompatible db files may be archived by the disposable operator.
        # Reset repairs readable caches without touching the authority.
        with serve_lock(self.path.parent, name=self.path.name + ".writer.lock"):
            with closing(self._open(write=True)) as db, db:
                if db.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
                    raise ValueError("Incompatible vector sidecar.")
                db.execute("DELETE FROM meta")
                db.execute("DELETE FROM memberships")
                db.execute("DELETE FROM chunks")
                db.execute("DELETE FROM parents")
                db.execute("DELETE FROM vectors")
