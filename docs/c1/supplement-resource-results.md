# C1 matched resource qualification

The blind relevance review is pending. No supplementary held-out rankings or
scores were produced. Retain BGE-small-en-v1.5 FP32 as the numerical reference.
INT8 reduced memory and construction time in both runs but failed batch
consistency. Production selection and C2 remain gated.

## Matched runs

Four sequential disposable runs used the same synthetic metadata and an
FP32–INT8–INT8–FP32 order. No models or dependencies were acquired. Model
hashes were the previously acquired FP32
`828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35`
and existing INT8
`6c09b0019d2f72058c72f39ca5b4f19e79edd65dbe944921c7395b74ddaeec43`.

| Metric | FP32 | INT8 |
| --- | ---: | ---: |
| Startup, session and tokenizer | 252–413 ms | 250–278 ms |
| Job peak plus supervisor private commit increase | 322.2–322.5 MiB | 197.0–198.0 MiB |
| Initial encode and checkpoint 1,000 unique passages | 44.85–45.67 s | 20.76–23.37 s |
| Incremental 100 changes plus 100 cache hits | 3.93–5.72 s | 2.40–3.07 s |
| First query, valid index | 37.6–37.9 ms | 56.7–58.9 ms |
| Warm query p95 | 28.3–47.6 ms | 39.5–46.7 ms |
| FP32 search vectors, ledger and simultaneous staging | 60.96 MiB | 60.96 MiB |
| Maximum singleton versus mixed-batch component error | 0 | 0.02262 |

Both artifacts explicitly rejected oversize text. The workload measured
19–75 tokens per passage including special tokens, median 45 and p95 75,
under a 128-token cap. Batch 8 used 4,427 actual tokens and 2,677 padding
tokens over 12 batches. Batch 16 used 8,868 actual tokens and 5,340 padding
tokens. Batch 1 had no pad tokens. FP32 encode plus tokenizer throughput
was 36.2–63.6, 27.1–47.3 and 30.9–46.4 embeddings/s at batches 1, 8 and 16.
INT8 measured 75.2–76.9, 65.7–66.1 and 61.4–69.6. The two dominant CPU
threads consumed 8.0–18.7 CPU seconds per batch sweep. Minor activity on
additional threads was recorded and does not establish a hard native CPU
thread cap. INT8 drift exceeded the existing FP32 parity tolerance as a
screen for changing representations. It is unsuitable as a drop-in
substitute pending separate integrity qualification.

Memory combines the OS Job Object peak for the full contained process tree
with measured supervising-process private commit increase. The worker job
was capped at 704 MiB, reserving 64 MiB of the 768 MiB incremental envelope.
An above-job-limit allocation was refused. The sidecar and latency targets
were met on the measured geometry. The retrieval probe uses a 20,040-vector
file built by repeating embeddings to exercise scan size, plus lexical
lookup over 1,000 synthetic records. First-query timing includes the first
query over that valid index, with OS cache uncontrolled. It excludes
production metadata joins, citation hydration and HTTP overhead. Actual
10,000-run initial construction and the 100,000-document index and staging
peaks remain unmeasured. The measured ~45 s for the 1,000 unique FP32
passages supports incremental checkpoints over rebuilding changed workspaces.

The prior 310 ms result covered short synthetic strings and NPY staging.
These longer passages, real SQLite commits and measured padding account
for the different workload. The cache hit in the old probe was separate.
The matched incremental test intentionally included 100 real cache hits.

## Recovery and independent containment checks

An interrupted worker committed 40 embeddings. Following confirmed job
termination a fresh worker reopened the ledger, validated the model hash,
reused the 40 entries and computed the remaining 40 in 1.90 s. This tests
committed batch durability, not production revision-aware publication.

Workers were created suspended and continuously assigned to a non-breakaway
Job Object. Cancellation reached zero active processes in 0.66 ms on the
probe. A forced supervisor crash cleaned up all three recorded identities
in 28.45 ms. The first crash harness assumed the virtualenv redirector had
one direct child and failed that assertion. The recorded supervisor was
stopped and its worker identities checked. The retry validated the
supervisor PID and creation time explicitly. An earlier reporting attempt
also used an incorrect peak-memory field name and was corrected before
the matched four-run sequence.

The worker could read a synthetic sentinel outside its assigned directory.
**Filesystem isolation remains unqualified**, independent of the passing
Job Object checks. Native egress, including brokered DNS, remains unresolved.
Shared Training Studio admission was not exercised by this disposable
supervisor. Neither firewall nor network configuration was changed.

Raw evidence is under `.cache/c1/resource-matched/`. The four measurements
and containment probes used the existing disposable runtime. Owner build
`0101612` and the disabled Stage 9 generation capability were verified.
