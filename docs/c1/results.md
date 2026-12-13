# C1 disposable qualification results

## Decision

Keep BGE-small-en-v1.5 FP32, 128 tokens and two compute threads as the reference
for follow-up experiments. Hold C2 pending owner review of benchmark coverage
and a production isolation design. No installed application runtime or
authoritative workspace was modified.

## Acquisition and reproduction

[Manifest](acquisition.json) pins the official MIT BGE revision
`5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`. The nine model, tokenizer and
reference files total 134,132,653 bytes and the 27 Windows CPython 3.12 wheels
total 57,383,183 bytes. Downloads matched published sizes and SHA-256 or Git
blob IDs. The venv was installed offline from those wheels and passed
`uv pip check`. The model ONNX SHA-256 is
`828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35`.
The [frozen corpus](corpus.json) SHA-256 is
`7936ae3f968505ed5a5b7e1b27ae8fba948e5f935856d875cd3fb77643f34013`.
Its wording was authored for this prototype and has no independent human
relevance review. The protocol's “human-authored” wording overstates that fact.

Run the disposable tools from the Stage 7 checkout. After restoring the
hash-verified files under `.cache/c1` and installing the pinned wheel set there,
run `scripts/c1/evaluate.py --reference --profile <output>` using that
environment's Python. Use `--split held_out` only after freezing the candidate.
Raw per-query ranks, topic slices, paired intervals and component timings are
in `.cache/c1/{development,held-out,runtime-only}.json`. Quantization probe
results are separate files in that directory.

## Numerical and ranking results

The tokenizer matched an independent WordPiece construction on the two
reference examples. ONNX ReferenceEvaluator and CPU ONNX Runtime matched
within 1.11e-7 maximum component error and 1.20e-7 cosine error. Pooling used
the published CLS configuration. Mixed-length batch padding and singleton
embeddings agreed on the tested pair. 384-dimensional finite unit embeddings,
oversize rejection and stable score ties passed their focused checks.

| Held-out semantic subset (80 queries) | Recall@10 | P@10 | MRR@10 | nDCG@10 |
| --- | ---: | ---: | ---: | ---: |
| BM25 literal AND | 0 | 0 | 0 | 0 |
| BGE dense FP32 | .644 | .129 | .578 | .539 |
| Hybrid RRF | .644 | .129 | .578 | .539 |

The paired topic bootstrap 95% interval for the nDCG improvement was
[.421, .658]. Topic nDCG ranged from .195 (new-domain transfer) to .919
(duplicate detection). Development dense/hybrid nDCG was .552 and recall .669.
The numerical uplift and non-regression gate passes on these judgments.
The paraphrase slice gives deployed literal-AND BM25 no hits, so it measures
semantic recovery. It does not validate useful fusion, complementary retrieval
or general recall. The 20 other held-out fixtures define exact-identifier and
abstention cases. The prototype verifies their labels and IDs only. It does
not exercise a new end-to-end router. Fifteen existing structured retrieval,
search and API tests passed. The frozen exact-metadata corpus stayed intact.

## Runtime and quantization

CPU session startup was 221 ms including tokenizer load. The 40-document
prototype built embeddings in 229 ms and its complete in-process retrieval
loop recorded 11.49 ms warm p95. The 20,040-vector synthetic scan used
29.36 MiB for FP32 vectors and took 31.67 ms first query and 28.27 ms warm p95,
including query encoding, file read and ranking. The 100-document
encode-and-stage probe took 310 ms with one demonstrated cache hit. This
excludes reconciliation, metadata joins, durable publication and the
complete 10,000-run workload. Storage overhead for a 100,000-document
published index and its staging generation remains unmeasured.

| Token cap | Batch 1 p95 / rate | Batch 8 p95 / rate | Batch 16 p95 / rate |
| --- | --- | --- | --- |
| 128 | 39 ms / 26.9 per s | 548 ms / 22.7 per s | 833 ms / 27.5 per s |
| 256 | 106 ms / 11.6 per s | 903 ms / 10.7 per s | 2,014 ms / 8.9 per s |

Two threads accounted for 90.2 CPU seconds during the batch timings.
Other measured threads accounted for about one CPU second combined.
Incremental private commit was 511.36 MiB in the runtime-only process.
The separate in-process reference-plus-profile run peaked at 791.61 MiB
incremental, above 768 MiB. This also includes the independent reference
interpreter. Full process-tree commit and actual enforcement remain
unqualified. Prefer 128 tokens and batch 1 or 8 until integrated measurements
justify another setting.

Development-only INT8 model weights reduced graph bytes from 133,093,490
to 33,807,386. Its nDCG was .561 and recall .675, with 7.78 ms retrieval p95
in a separate run. FP16 vector storage matched FP32 rankings on development
metrics. INT8 vector storage nDCG was .553 and recall .675. The storage probes
decode and normalize before exact FP32 scoring, so they do not establish a
memory or throughput improvement. Neither quantization path is selected.

## Safety and remaining gate

ONNX used standard domains and no external weights. The loader used local
artifacts with Python socket connections blocked. Native traffic was not
independently observed. The first cancellation harness incorrectly assumed
Python had no children. The corrected test observed the Windows venv child
and confirmed the owned tree exited in 28.36 ms. Continuous Job Object
containment, parent-crash recovery and permanent egress enforcement are
unqualified. There were no firewall, adapter or OS policy changes.

A follow-up should add a separately frozen, owner-reviewed split with partial
lexical overlap, naturally occurring hard negatives and independently judged
links. Keep this corpus and its scores intact. Establish the embedding
isolation prerequisite before any production runtime selection. Owner
build `0101612`, Stage 9 gates, schema 5 and the 32 issue records remain in place.
