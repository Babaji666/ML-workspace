"""Synthetic-only workload for comparing the two already acquired BGE artifacts."""

import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

# The isolated launcher inserts this script directory only.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import Encoder, ms, np, percentile, psutil

TEMPLATES = (
    "Validation accuracy and precision were measured on a held out patient cohort.",
    "The classifier was trained with a deterministic split and fixed random seed.",
    "This dataset contains duplicate sensor readings and incomplete pressure measurements.",
    "The deployed pipeline uses a standard scaler fitted on the training subset.",
    "The registered estimator exports model weights and an evaluation manifest.",
)


def corpus():
    return [
        f"Experiment {i}: " + " ".join(TEMPLATES[(i + j) % 5] for j in range(1 + i % 5))
        for i in range(1000)
    ]


def token_counts(encoder, texts):
    return (
        [len(t.ids) for t in encoder.tokenizer.encode_batch(texts)]
        if not encoder.tokenizer.padding
        else [sum(t.attention_mask) for t in encoder.tokenizer.encode_batch(texts)]
    )


def encode(encoder, texts, batch):
    return np.concatenate(
        [encoder.embed(texts[i : i + batch]) for i in range(0, len(texts), batch)]
    )


def write_batches(db, encoder, texts, limit=None):
    computed = hits = 0
    for i in range(0, len(texts), 8):
        pairs = [(hashlib.sha256(t.encode()).hexdigest(), t) for t in texts[i : i + 8]]
        pending = [
            (key, t)
            for key, t in pairs
            if not db.execute("SELECT 1 FROM cache WHERE digest=?", (key,)).fetchone()
        ]
        hits += len(pairs) - len(pending)
        if pending:
            vectors = encoder.embed([p[1] for p in pending])
            with db:
                db.executemany(
                    "INSERT INTO cache VALUES (?,?)",
                    [(p[0], v.tobytes()) for p, v in zip(pending, vectors)],
                )
            computed += len(pending)
        if limit is not None and computed >= limit:
            break
    return computed, hits


def benchmark(folder, artifact):
    start = time.perf_counter()
    encoder = Encoder(artifact)
    startup = ms(start)
    texts = corpus()
    lengths = token_counts(encoder, texts)
    assert max(lengths) <= 128
    singles = encode(encoder, texts[:16], 1)
    mixed = encode(encoder, texts[:16], 16)
    padding_error = float(np.max(abs(singles - mixed)))
    try:
        encoder.embed(["too long " * 150])
    except ValueError:
        overflow = "rejected"
    else:
        raise AssertionError("Oversize was silently accepted")
    proc = psutil.Process()
    baseline = {t.id: t.user_time + t.system_time for t in proc.threads()}
    batch_results = []
    for batch in (1, 8, 16):
        elapsed, tokens, padded = [], 0, 0
        for i in range(0, 12 * batch, batch):
            records = texts[i : i + batch]
            lens = lengths[i : i + batch]
            timer = time.perf_counter()
            encoder.embed(records)
            elapsed.append(ms(timer))
            tokens += sum(lens)
            padded += len(lens) * max(lens) - sum(lens)
        batch_results.append(
            {
                "batch": batch,
                "inference_plus_tokenizer_p95_ms": percentile(elapsed),
                "embeddings_per_second": 1000 * 12 * batch / sum(elapsed),
                "actual_tokens": tokens,
                "padding_tokens": padded,
            }
        )
    threads = {
        str(t.id): round(t.user_time + t.system_time - baseline.get(t.id, 0), 4)
        for t in proc.threads()
        if t.user_time + t.system_time - baseline.get(t.id, 0) > 0.015
    }

    ledger = folder / "ledger.sqlite"
    start = time.perf_counter()
    with sqlite3.connect(ledger) as db:
        db.execute("CREATE TABLE cache(digest TEXT PRIMARY KEY, vector BLOB)")
        assert write_batches(db, encoder, texts, limit=40) == (40, 0)
    with sqlite3.connect(ledger) as db:
        recovered = write_batches(db, encoder, texts)
        assert recovered == (960, 40)
        assert db.execute("SELECT count(*) FROM cache").fetchone()[0] == 1000
        rows = db.execute("SELECT vector FROM cache ORDER BY digest").fetchall()
    initial = ms(start)
    start = time.perf_counter()
    changed = [t + " Retest." for t in texts[:100]]
    with sqlite3.connect(ledger) as db:
        incremental = write_batches(db, encoder, changed + texts[100:200])
        assert incremental == (100, 100)
    update = ms(start)
    native = np.concatenate([np.frombuffer(row[0], dtype=np.float32)[None] for row in rows])
    matrix = np.tile(native, (21, 1))[:20040]
    target = folder / "vectors.npy"
    stage = folder / "vectors.staged.npy"
    np.save(target, matrix)
    np.save(stage, matrix)
    storage = sum(p.stat().st_size for p in (target, stage, ledger))
    del matrix
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE fts USING fts5(body)")
        db.executemany("INSERT INTO fts VALUES (?)", [(t,) for t in texts])
        samples = []
        for _ in range(41):
            start = time.perf_counter()
            vector = encoder.embed(["Find a run that used a fixed random seed"])[0]
            scores = np.load(target, mmap_mode="r") @ vector
            np.lexsort((np.arange(scores.size), -scores))[:50]
            db.execute(
                "SELECT rowid FROM fts WHERE fts MATCH ? ORDER BY rank LIMIT 50",
                ("random AND seed",),
            ).fetchall()
            samples.append(ms(start))
    report = {
        "model": str(artifact),
        "startup_ms": startup,
        "padding_error": padding_error,
        "oversize": overflow,
        "lengths": {
            "min": min(lengths),
            "median": sorted(lengths)[500],
            "max": max(lengths),
            "p95": percentile(lengths),
        },
        "batches": batch_results,
        "native_thread_cpu_seconds": threads,
        "initial1000_ms": initial,
        "recovery": {"reused": 40, "computed": 960},
        "incremental_ms": update,
        "incremental_counts": incremental,
        "storage_bytes_with_staging": storage,
        "cold_retrieval_ms": samples[0],
        "warm_p95_ms": percentile(samples[1:]),
        "scope": "synthetic 1,000 distinct passages; scan repeats vectors for geometry only",
        "outside_worker_directory_readable": (
            folder.parent.joinpath("broker-only-fixture.txt").read_bytes()
            == b"synthetic broker sentinel"
        ),
    }
    (folder / "result.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    mode, directory, model = sys.argv[1:]
    folder = Path(directory)
    artifact = Path(model)
    if mode == "measure":
        benchmark(folder, artifact)
    elif mode == "limit":
        try:
            bytearray(705 * 1024 * 1024)
        except MemoryError:
            (folder / "limit.json").write_text('{"above_job_limit":"refused"}')
        else:
            raise AssertionError("Allocation exceeded configured Job Object limit")
    elif mode in {"checkpoint", "resume"}:
        records = corpus()[:80]
        encoder = Encoder(artifact)
        prior = folder.parent / "ledger-checkpoint" / "restart.sqlite"
        key = hashlib.sha256(artifact.read_bytes()).hexdigest()
        with sqlite3.connect(prior) as db:
            if mode == "checkpoint":
                db.execute("CREATE TABLE identity (model_hash TEXT)")
                db.execute("CREATE TABLE cache(digest TEXT PRIMARY KEY, vector BLOB)")
                db.execute("INSERT INTO identity VALUES (?)", (key,))
                db.commit()
                assert write_batches(db, encoder, records, limit=40) == (40, 0)
            else:
                assert db.execute("SELECT model_hash FROM identity").fetchone() == (key,)
                timer = time.perf_counter()
                assert write_batches(db, encoder, records) == (40, 40)
                assert db.execute("SELECT count(*) FROM cache").fetchone() == (80,)
                (folder / "recovery.json").write_text(
                    json.dumps({"elapsed_ms": ms(timer), "reused": 40, "computed": 40})
                )
        if mode == "checkpoint":
            (folder / "ready").touch()
            while True:
                time.sleep(1)
    else:
        encoder = Encoder(artifact)
        (folder / "ready").touch()
        while True:
            encoder.embed(["Synthetic embedding cancellation probe"] * 8)
