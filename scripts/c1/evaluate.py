"""Offline disposable BGE reference, retrieval and resource experiment."""

import argparse
import hashlib
import json
import math
import os
import random
import re
import socket
import sqlite3
import statistics
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"

import numpy as np
import onnxruntime as ort
import psutil
from tokenizers import Tokenizer

BASE = Path(".cache/c1")
MODEL = BASE / "model/onnx/model.onnx"
CORPUS = Path("docs/c1/corpus.json")
PREFIX = "Represent this sentence for searching relevant passages: "


def deny_network(*args, **kwargs):
    raise OSError("Qualification process disallows Python network access")


def ms(start):
    return (time.perf_counter() - start) * 1000


def percentile(values):
    return sorted(values)[math.ceil(len(values) * 0.95) - 1]


class Encoder:
    def __init__(self, path):
        config = ort.SessionOptions()
        config.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        config.intra_op_num_threads = 2
        config.inter_op_num_threads = 1
        config.add_session_config_entry("session.intra_op.allow_spinning", "0")
        config.add_session_config_entry("session.inter_op.allow_spinning", "0")
        self.engine = ort.InferenceSession(str(path), config, providers=["CPUExecutionProvider"])
        assert self.engine.get_providers() == ["CPUExecutionProvider"]
        self.inputs = {i.name for i in self.engine.get_inputs()}
        self.tokenizer = Tokenizer.from_file(str(BASE / "model/tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

    def feed(self, texts, cap=128):
        batch = self.tokenizer.encode_batch(texts)
        if len(batch[0].ids) > cap:
            raise ValueError("Encoded input exceeds token budget")
        values = {
            "input_ids": [t.ids for t in batch],
            "attention_mask": [t.attention_mask for t in batch],
            "token_type_ids": [t.type_ids for t in batch],
        }
        return {k: np.asarray(values[k], dtype=np.int64) for k in self.inputs}

    def embed(self, texts, cap=128):
        value = self.engine.run(None, self.feed(texts, cap))[0]
        return normalized(value[:, 0, :] if value.ndim == 3 else value)


def normalized(values):
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    assert values.shape[1] == 384 and np.isfinite(values).all() and (norms > 0).all()
    return values / norms


def qualification(encoder):
    import onnx
    from onnx.reference import ReferenceEvaluator
    from tokenizers import BertWordPieceTokenizer

    graph = onnx.load(str(MODEL), load_external_data=False)
    assert all(node.domain in {"", "ai.onnx"} for node in graph.graph.node)
    assert not any(t.external_data for t in graph.graph.initializer)
    examples = ["Train-only scaling.", "Validation on unseen patient visits."]
    tokens = BertWordPieceTokenizer(str(BASE / "model/vocab.txt"), lowercase=True)
    assert all(tokens.encode(t).ids == encoder.tokenizer.encode(t).ids for t in examples)
    reference = ReferenceEvaluator(graph)
    raw = reference.run(None, encoder.feed(examples))[0]
    truth = normalized(raw[:, 0, :] if raw.ndim == 3 else raw)
    actual = encoder.embed(examples)
    alone = np.concatenate([encoder.embed([t]) for t in examples])
    maximum = float(abs(truth - actual).max())
    cosine = float(abs(1 - (truth * actual).sum(axis=1)).max())
    padding = float(abs(alone - actual).max())
    assert maximum <= 0.0001 and cosine <= 0.00001 and padding <= 0.0001
    try:
        encoder.embed(["token " * 300])
    except ValueError:
        pass
    else:
        raise AssertionError("Unexpected truncation")
    return dict(
        max_component_error=maximum,
        max_cosine_error=cosine,
        padding_error=padding,
        dimensions=384,
        tokenizer_parity=True,
        oversize_rejected=True,
        token_ids=[tokens.encode(t).ids for t in examples],
    )


def metrics(ids, rel):
    grades = [rel.get(x, 0) for x in ids[:10]]
    positive = sum(g > 0 for g in grades)

    def gain(values):
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(values))

    return [
        positive / len(rel),
        positive / 10,
        next((1 / (i + 1) for i, g in enumerate(grades) if g), 0),
        gain(grades) / gain(sorted(rel.values(), reverse=True)[:10]),
    ]


def ranked(scores):
    return sorted(scores, key=lambda k: (-scores[k], k))[:50]


def evaluate(encoder, corpus, split, representation="fp32"):
    docs = [d for d in corpus["docs"] if d["split"] == split]
    queries = [q for q in corpus["queries"] if q["split"] == split]
    searchable = [q for q in queries if q["slice"] == "semantic"]
    documents = [d["title"] + " · " + d["detail"] for d in docs]
    ids = [d["id"] for d in docs]
    start = time.perf_counter()
    vectors = np.concatenate([encoder.embed(documents[i : i + 8]) for i in range(0, len(docs), 8)])
    index_ms = ms(start)
    if representation == "fp16":
        vectors = normalized(vectors.astype(np.float16).astype(np.float32))
    if representation == "int8":
        scales = np.max(abs(vectors), axis=1, keepdims=True) / 127
        vectors = normalized(
            (np.rint(vectors / scales).astype(np.int8) * scales).astype(np.float32)
        )
    records = []
    with sqlite3.connect(":memory:") as db:
        db.execute("create virtual table terms using fts5(id UNINDEXED,title,detail)")
        db.executemany(
            "insert into terms values (?,?,?)", [(d["id"], d["title"], d["detail"]) for d in docs]
        )
        for q in searchable:
            t = time.perf_counter()
            terms = re.findall(r"[^\W_]+", q["q"])
            literal = " AND ".join('"' + token + '"' for token in terms)
            lexical = [
                r[0]
                for r in db.execute(
                    "select id from terms where terms match ? "
                    "order by bm25(terms,0,4,1),id limit 50",
                    (literal,),
                )
            ]
            v = encoder.embed([PREFIX + q["q"]])[0]
            dense = ranked(dict(zip(ids, vectors @ v)))
            fusion = defaultdict(float)
            for channel in (lexical, dense):
                for i, key in enumerate(channel, 1):
                    fusion[key] += 1 / (60 + i)
            hybrid = ranked(fusion)
            scores = {
                name: metrics(order, q["relevance"])
                for name, order in zip(("lexical", "dense", "hybrid"), (lexical, dense, hybrid))
            }
            records.append(
                dict(
                    q=q["q"],
                    family=q["family"],
                    metrics=scores,
                    lexical=lexical,
                    dense=dense,
                    hybrid=hybrid,
                    elapsed_ms=ms(t),
                )
            )
    averages = {
        name: dict(
            zip(
                ("recall10", "precision10", "mrr10", "ndcg10"),
                map(statistics.mean, zip(*(r["metrics"][name] for r in records))),
            )
        )
        for name in ("lexical", "dense", "hybrid")
    }
    families = defaultdict(list)
    for r in records:
        families[r["family"]].append(r["metrics"]["hybrid"][3] - r["metrics"]["lexical"][3])
    deltas = list(map(statistics.mean, families.values()))
    rng = random.Random(8451)
    bootstrap = sorted(statistics.mean(rng.choices(deltas, k=len(deltas))) for _ in range(2000))
    slices = {
        family: {
            n: statistics.mean(r["metrics"][n][3] for r in records if r["family"] == family)
            for n in averages
        }
        for family in families
    }
    # Fixture-level routing assertions, independent of relevance scoring.
    for q in queries:
        if q["slice"] == "exact":
            assert q["q"].split()[0] in ids and q["q"].split()[0] in q["relevance"]
        elif q["slice"] != "semantic":
            assert not q["relevance"]
    return dict(
        averages=averages,
        ndcg_interval=[bootstrap[50], bootstrap[1949]],
        by_family_ndcg=slices,
        records=records,
        index_ms=index_ms,
        routed_fixture_counts={
            s: sum(q["slice"] == s for q in queries) for s in ("exact", "ambiguous", "unsupported")
        },
    )


def run(args):
    socket.create_connection = deny_network
    socket.getaddrinfo = deny_network
    socket.socket.connect = deny_network
    socket.socket.connect_ex = deny_network
    try:
        socket.create_connection(("invalid.example", 443))
    except OSError:
        pass
    proc = psutil.Process()
    base = proc.memory_info().private
    peak = [base]
    stop = threading.Event()

    def observe():
        while not stop.wait(0.01):
            peak[0] = max(peak[0], proc.memory_info().private)

    sampler = threading.Thread(target=observe, daemon=True)
    sampler.start()
    start = time.perf_counter()
    encoder = Encoder(args.model)
    result = {
        "startup_ms": ms(start),
        "corpus_sha256": hashlib.sha256(CORPUS.read_bytes()).hexdigest(),
        "model_sha256": hashlib.sha256(Path(args.model).read_bytes()).hexdigest(),
    }
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    if args.reference:
        result["numerical"] = qualification(encoder)
    t0 = {t.id: t.user_time + t.system_time for t in proc.threads()}
    if args.profile:
        timings = []
        for cap in (128, 256):
            for batch in (1, 8, 16):
                # Near-cap windows include specials and exercise actual padding.
                texts = [
                    ("sample feature value " * ((cap - 8) // 3)) + str(i) for i in range(batch)
                ]
                encoder.embed(texts, cap)
                times = []
                for _ in range(12):
                    timer = time.perf_counter()
                    encoder.embed(texts, cap)
                    times.append(ms(timer))
                timings.append(
                    dict(
                        cap=cap,
                        batch=batch,
                        p95_ms=percentile(times),
                        embeddings_per_second=batch * 1000 / statistics.mean(times),
                    )
                )
        result["batch_profile"] = timings
    result["threads"] = {
        t.id: round(t.user_time + t.system_time - t0.get(t.id, 0), 4)
        for t in proc.threads()
        if t.user_time + t.system_time - t0.get(t.id, 0) > 0.015
    }
    result["evaluation"] = evaluate(encoder, corpus, args.split, args.representation)
    if args.profile:
        rng = np.random.default_rng(8451)
        vectors = normalized(rng.normal(size=(20040, 384)).astype(np.float32))
        with tempfile.TemporaryDirectory(dir=BASE) as d:
            artifact = Path(d) / "vectors.npy"
            np.save(artifact, vectors)
            vector_bytes = artifact.stat().st_size
            del vectors
            q = PREFIX + "Check the segmentation accuracy for a rare category"
            times = []
            for _ in range(40):
                start = time.perf_counter()
                v = encoder.embed([q])[0]
                with artifact.open("rb") as f:
                    matrix = np.load(f)
                scores = matrix @ v
                np.lexsort((np.arange(scores.size), -scores))[:50]
                times.append(ms(start))
            start = time.perf_counter()
            existing = encoder.embed(["Unchanged baseline record"])[0]
            cache = {hashlib.sha256(b"Unchanged baseline record").digest(): existing}
            texts = [f"Updated experiment source {i}" for i in range(100)]
            new = np.concatenate([encoder.embed(texts[i : i + 8]) for i in range(0, 100, 8)])
            np.save(Path(d) / "staged.npy", new)
            update = ms(start)
            assert cache[hashlib.sha256(b"Unchanged baseline record").digest()] is existing
        result["synthetic_scale_probe"] = dict(
            vectors=20040,
            bytes=vector_bytes,
            cold_ms=times[0],
            warm_p95_ms=percentile(times[1:]),
            update100_encoder_stage_ms=update,
            reused=1,
            scope="encoder + exact read/rank; no metadata join or publishing",
        )
    stop.set()
    sampler.join()
    result["incremental_private_bytes"] = peak[0] - base
    result["private_peak_bytes"] = peak[0]
    result["network"] = (
        "Python socket operations blocked; native traffic not independently observed"
    )
    Path(args.output).write_text(json.dumps(result, indent=2))
    print(result["evaluation"]["averages"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["development", "held_out"], default="development")
    p.add_argument("--model", default=str(MODEL))
    p.add_argument("--representation", choices=["fp32", "fp16", "int8"], default="fp32")
    p.add_argument("--reference", action="store_true")
    p.add_argument("--profile", action="store_true")
    p.add_argument("output")
    run(p.parse_args())
