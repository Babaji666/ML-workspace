# Stage 10 C2 — bounded implementation proposal

C1 is closed as a research milestone at accepted commits `f6bcc7f` and
`ff0069c`. BGE-small-en-v1.5 FP32 scored **.732 nDCG@10**, **.750 Recall@10**
and **3/5 complete evidence sets at 10**. The selected hybrid produced
identical rankings and failed the added-value gate. INT8 remains experimental
after 0.02262 maximum component drift between singleton and mixed batches.
The judgments were AI-assisted and owner-approved. They did not receive
independent blind human review. [C1 results](supplement-results.md) and
[resource evidence](supplement-resource-results.md) remain the reference.
The evidence inventory identifies the original files by SHA-256.

## A. Synthetic vector infrastructure

Reuse the existing evidence projections, typed requests, revision-bound
citation resolver and workspace identity in `intelligence.py`. Borrow the
read-only source connection, bounded work and last-look verification from
`evidence_search.py`. Keep its FTS index and API independently operational.
Reuse the C1 embedding fixture and measured FP32 adapter only in disposable
qualification. Use deterministic fake vectors for application-side tests.

Define an internal batch port over bounded text plus stable chunk IDs.
A backend declares its model, tokenizer, preprocessing and numerical
identity. Responses bind each ID to a finite, 384-component FP32 vector.
A deterministic fixture can implement this port in tests without a worker.
Only declared fields already eligible for indexing may be rendered. Keep
small records whole. Split long fields on structural boundaries, retain the
parent ID and field path, and count special tokens and prefixes in the
128-token budget. Explicitly reject a field that cannot be split safely.

Use a workspace-local, versioned derived SQLite sidecar with FP32 BLOBs,
indexed filter and parent columns, and separate staging and active
generations inside the database. An embedding key includes exact rendered
content digest, model/tokenizer and preprocessing hashes, precision and
chunk-policy version. Scope reuse to the workspace. Keep evidence
identity and revision separate from vector identity so shared content
never merges distinct citations. A single writer checkpoints each
validated batch with source revision, page cursor and content identities
in one transaction. Reconcile additions, edits and deletions, with a
second source-revision check before publication. Switch the active
generation atomically inside a transaction. Readers use a pinned
generation and revalidate authorized hits against current authoritative
data before returning. An old generation may be reused only if its
source revision still matches. Interrupted, corrupt or incompatible
staging is discarded or rebuilt from verified checkpoints. Account for
database, scratch, journals and old reader pages under one disk cap.
Never alter schema 5.

Filter before scanning. Compute exact cosine by bounded FP32 dot products
over validated normalized vectors. Reject zero norms, nonfinite values,
wrong dimensions and mismatched checksums. Keep bounded top-k with a stable
source/chunk-ID tie-break. Carry deadlines and cancellation through scoring,
batch writes and recovery. Retain only the allowed staging generation.
No owner-facing semantic route is needed for this package. Reuse existing
inactive capability reporting, and exercise the internal service in a
synthetic harness.

## B. Bounded evidence relationships and qualification

Reuse Registry's run/artifact identity, Explorer's recorded dataset version
and experiment joins, and the comparison validators for dataset digests,
evaluation and partitions. Use a small allowlist of typed, directional
relationships with provenance. A membership edge can support navigation.
An evaluation edge needs validated evaluation evidence. A dataset attached
to a run does not establish an external evaluation population, and a common
experiment does not establish scientific comparability.

Pilot expansion from at most five authorized ranked parents, one hop and
at most three neighbors per parent. Use a visited set keyed by source ID
and revision, deduplicate repeated chunks, and keep an explicit total
candidate cap. Resolve explicit IDs exactly, refuse ambiguity, and apply
scope and authorization before each expansion and again at citation time.
Fill independently required evidence roles using distinct corroborating
sources. Keep expansion reasons and source references, and abstain when
a required edge or role is absent. Withhold unsupported graph traversal,
cross-workspace joins and similarity-inferred links.

Build fresh synthetic tests that distinguish frozen external scoring from
target-domain adaptation, ordered validation from shuffled holdout, and
retraining after feature omission from permutation importance. Exercise
an external score with and without a separately verified acquisition
source. Record irrelevant top-three items and complete sets at 3, 5 and 10.
C1 misses motivate these tests. Its held-out set remains historical, with
no tuning or reuse as a new qualification partition. Freeze new
development and held-out families and owner-reviewed relevance before
any ranking changes.

Before implementation freeze matched baselines, fixture geometry and gates.
Write failing tests for token accounting, oversize handling, batch parity,
cache invalidation, stable ties, filter precedence, revision races,
interrupted checkpoint resume, atomic publication, deletion, corrupted
vectors, cancellation, permission refusal and no fallback to stale data.
Add graph cycle, fan-out, wrong edge type, role duplication and exact-ID
tests. Verify structured and lexical capability when vectors are disabled,
busy or damaged. Consolidate the installed-wheel and disposable rollback
checks once. Keep Explorer at four queries, Registry listing at zero
per-row blob reads and startup JavaScript at 120 KiB gzip. Preserve the
existing Registry 15 ms and large-index findings.

Use the same 768 MiB attributable incremental private commit and
512 MiB vector storage including staging ceilings, one worker and two
compute threads. Keep warm p95 ≤750 ms, valid-index cold p95 ≤2 s and
100 changed documents ≤15 s on the matched primary workload. Measure
10,000-run indexing and 100,000-document scan plus staging separately.
Keep the C1 relevance gates as recorded, and require improvement on a
fresh holdout before promoting a changed retrieval policy. Compare
length-bucketed batches against fixed batches for padding, parity and
cancellation delay. Preserve the canonical ordering in the published
index, regardless of batch order. Measure cache hits, misses and parent
overhead separately. Do not infer production performance from the earlier
synthetic scan.

## Activation boundary

Synthetic development can qualify the contracts, storage, search,
relationships and failure recovery without running a model. Disposable
qualification can use the existing pinned BGE FP32 worker with synthetic,
non-confidential inputs, verified resource limits and process cleanup.
Use a separate disposable workspace and count all attributable resources.
The owner runtime remains disabled for semantic execution and owner
evidence never enters the unqualified worker.

Production requires independently demonstrated least-privilege filesystem
access, native egress prevention covering the embedding identity,
descendants and brokered resolution, and shared Training Studio admission
in both directions. Prove release only after confirmed process-tree exit
and durable recovery. The existing Job Object tests do not qualify those
three gates. Reuse process-tree primitives only where appropriate. Keep
those activation prerequisites explicit without reopening Stage 9 research.
An installed candidate and rollback rehearsal are required before separate
owner activation approval. Defer INT8, hybrid defaults, generated answers,
cross-encoders, graph databases, ANN, new models and dependencies.
