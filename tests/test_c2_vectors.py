import math
import sqlite3
from array import array
from dataclasses import replace

import pytest

from ml_workspace.intelligence import cite
from ml_workspace.vector_index import BackendIdentity, Scope, VectorIndex, chunks, pack


class Backend:
    identity = BackendIdentity(*(str(i) for i in range(8)))

    def __init__(self):
        self.calls = []

    def count(self, text):
        return len(text.split()) + 2  # Synthetic special tokens.

    def embed(self, batch):
        self.calls.extend(batch)
        return [array("f", [1] + [0] * 383) for _ in batch]


def evidence(name, detail="same"):
    return cite("test", "run", name, "record", detail, "runs.status", "#/runs/" + name, detail)


def fixture(tmp_path, budget=512 * 1024**2):
    rows = [evidence("a"), evidence("b")]
    stamp = [1]
    backend = Backend()
    index = VectorIndex(tmp_path / "vectors.sqlite", "test", backend, budget)
    source = lambda: str(stamp[0])
    return index, backend, rows, stamp, source


def test_chunk_budget_and_invalid_vectors():
    backend = Backend()
    text = " ".join(["word"] * 310)
    parts = chunks(backend, text)
    assert all(backend.count(p) <= 128 for p in parts)
    assert " ".join(parts) == text
    backend.count = len
    with pytest.raises(ValueError):
        chunks(backend, "x" * 130)
    for bad in ([1], [math.nan] * 384, [0] * 384, [2] * 384):
        with pytest.raises(ValueError):
            pack(bad)


def test_reuse_order_filter_and_delete(tmp_path):
    index, backend, rows, stamp, source = fixture(tmp_path)
    stats = index.build(rows, source)
    assert stats.computed == 2 and stats.reused == 2
    assert [r.evidence.id for r in index.search("record", source, lambda r: True)] == ["a", "b"]
    assert [
        r.evidence.id
        for r in index.search("record", source, lambda r: r.id == "b", scope=Scope(kind="run"))
    ] == ["b"]
    stamp[0] += 1
    with pytest.raises(ValueError, match="stale"):
        index.search("record", source, lambda r: True)
    updated = index.build(rows[1:], source)
    assert updated.computed == 0
    assert [r.evidence.id for r in index.search("record", source, lambda r: True)] == ["b"]
    backend.identity = replace(backend.identity, pooling="changed")
    assert index.build(rows[1:], source).computed == 2


def test_cancel_resume_and_corrupt(tmp_path):
    index, _, rows, stamp, source = fixture(tmp_path)
    index.build(rows, source)
    rows = [evidence("a", "changed"), evidence("b", "other")]
    stamp[0] += 1
    with pytest.raises(InterruptedError):
        index.build(rows, source, batch_size=1, after_batch=lambda: stop())
    assert index.build(rows, source, batch_size=1).resumed == 1
    with pytest.raises(InterruptedError):
        index.search("record", source, lambda _: True, cancelled=lambda: True)
    with sqlite3.connect(index.path) as db:
        db.execute("UPDATE vectors SET value=zeroblob(1536)")
    with pytest.raises(ValueError, match="checksum"):
        index.search("record", source, lambda _: True)
    index.reset()
    assert index.build(rows, source).computed > 0


def stop():
    raise InterruptedError


def test_revision_race_and_disk_quota(tmp_path):
    index, _, rows, stamp, source = fixture(tmp_path)

    def change():
        stamp[0] += 1

    with pytest.raises(ValueError, match="revision"):
        index.build(rows, source, after_batch=change)
    with pytest.raises(ValueError, match="stale"):
        index.search("record", source, lambda _: True)
    small = VectorIndex(tmp_path / "small.sqlite", "test", Backend(), 96 * 1024)
    with pytest.raises((ValueError, sqlite3.Error)):
        small.build([evidence(str(i), str(i)) for i in range(100)], source)
