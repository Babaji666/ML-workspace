# Stage 10 C2 qualification — 2026-12-13

C2 is an internal candidate for owner review. The installed disposable wheel
is `3344fa9`. Its SHA-256 is
`93e87bdecb0cfc8e6b8ad264051ba088d75bf1285ae06c59382893a0c6f766b6`.
The pre-edit freeze is `8bd01e5` and the initial implementation is `8394cbe`.
The final wheel also verifies response IDs explicitly before persisting a batch.
[Contracts](c2-contract.md) · [Frozen criteria](c2-freeze.md)

## Integrated index measurements

The final wheel indexed real schema-5 run records in a disposable workspace
seeded with 10,000 synthetic runs. BGE-small-en-v1.5 FP32 ran with the existing
Windows qualification Job Object and two encoder threads. The system used no
owner evidence. Retrieval measured scoped SQL joins, authority revision
checks, exact ranking and reopening up to ten citations.

| Primary measurement | Observed | Frozen ceiling |
| --- | ---: | ---: |
| Valid-index cold p95, 20 new SQLite and authority sessions | 246.7 ms | 2 s |
| Warm p95, 40 requests | 195.3 ms | 750 ms |
| Re-index 100 changed runs, including revision opening | 4.39 s | 15 s |
| Peak attributable private commit, worker tree plus supervisor increment | 270.52 MiB | 768 MiB |
| Peak sidecar plus journal, incremental | 11.60 MiB | 512 MiB |

The encoder remained loaded and OS caches were uncontrolled for the cold
session measurements. OS-cold startup p95 was not measured. The separate
batch probe measured a 315 ms encoder initialization. The initial authority
index build took 12.25 s after opening the source. It encoded 1,080 unique
field keys and reused 18,920 references. After 100 run-status edits the
authority revision changed and four vectors missed the cache while 19,996
references reused it. This workload does not model 100 unique long text
edits. The Job Object drained to zero active processes when the replay ended.

The separate 100,000-document synthetic stress build encoded 100,001 unique
keys in 86.70 s. Exact scan took 3.83 s and staging after 100 distinct key
changes took 38.42 s. Peak database plus journal was 221.49 MiB, and sampled
incremental commit was 33.22 MiB for initial construction. This enumeration
cost exceeds the primary workload's 15-second update budget at stress scale.
No interactive 100,000-document performance claim is supported. This stress
run preceded the explicit batch response-ID correction. The earlier layout
exhausted the sidecar and missed warm p95 on the 10,000-run benchmark. That
evidence is retained separately from the revised layout results.

## FP32 batching and relationship pilot

On 96 passages of 10–103 inclusive tokens, fixed batching at 16 inputs
took 3.07–3.32 s over two matched replays. Sorting by length before
forming batches gave 1.69–1.72 s per replay. Padding fell from 4,920 to 488
tokens. Restoring canonical input order gave zero component drift and
2.38e-7 cosine error, within the retained C1 limits. Observed cooperative
cancellation at the end of a longest batch was 523 ms fixed and 508 ms
length-aware. The full attributable Job Object peak bound was 288.12 MiB.
These are disposable measurements and do not change the deployed policy.
Earlier probe attempts rejected oversized fixture text or failed startup
because the two disposable environments had different dependency versions.
The offline wheel rehearsal used Python 3.12 after the default Python 3.14
environment lacked cached ML packages. No dependencies were downloaded.

On three development and three held-out controlled relationship cases,
complete independent evidence sets at 3, 5 and 10 went from 0/3 to 3/3 in
each partition. nDCG@3 rose from .613 to .920. Irrelevant top-three results
remained one per case and no irrelevant neighbor was added. Membership
decoys represented adaptation, shuffled holdout and permutation importance.
The pilot tests explicit edge handling against scripted evidence. It does
not establish general relevance gains, satisfy independent owner judgment
of a fresh ranking corpus or promote a retrieval policy. C1's exact-metadata
and semantic evidence and the failed hybrid added-value gate are unchanged.

## Verification and open gates

The consolidated run passed 279 Python tests, including both archived
compatibility inputs, and 96 Chromium tests. There was one upstream
TestClient deprecation warning and no reported skipped test. After the
response-ID correction, 25 focused C2, API and Intelligence tests passed,
including 10 C2 tests. Covered cases include token bounds, cancellation,
checkpoint prefix drift and restart, concurrent sealed-generation reads,
single-writer refusal, deletion, corrupt vectors, scope, citation freshness
and the disk limit. The disk exhaustion check used a capped SQLite file.
The complete wheel rehearsal preserved schema 5 and both disposable dataset
payloads through `0101612 → 3344fa9 → 0101612`, verified 12 served asset
hashes, and exercised structured retrieval, lexical search and citation
reopening. The startup JavaScript measured 116,986 gzip bytes, under 120 KiB.
Semantic requests have no route and Laboratory verification and generation
were refused with stale and inherited qualification configuration.

A first inherited-path control measured Registry at 18.06 ms p95 and
crossed the existing investigation band. The same-interpreter ABBA replay
at 10,000 runs measured Registry at 22.12/18.22 ms for the pre-C2
baseline and 13.80/13.87 ms for C2. Structured p95 was 6.95/7.62 ms
baseline and 4.42/4.97 ms C2. Lexical was 4.47/5.60 ms baseline and
4.34/4.25 ms C2. No repeatable increase appeared in this replay. These
results retain the absolute target and do not clear the earlier failures.

S10-004 remains open. The earlier native filesystem isolation test failed.
Native outbound and brokered egress prevention and bidirectional Training
Studio admission with durable recovery remain unqualified. This checkpoint
does not validate a production embedding runtime. The absolute 15 ms
Registry target, existing small-load findings and roughly 191,000-document
lexical cut-off remain open. Explorer stays at four queries and Registry
listing uses zero blob reads. All 35 issue records are preserved. Owner port
8010 remains at `0101612`, with the Laboratory and semantic gates closed.
No owner workspace content was embedded.

Raw synthetic results and logs are under `.cache/c2/`. Key evidence is
`integrated-final/result.json`, `integrated-final/boundary.json`,
`fp32-c/result.json`, `stress-c/results.json`, `pytest.log`,
`playwright.log`, `focused-final.log` and
`final-wheel/rollback-evidence.json`.
