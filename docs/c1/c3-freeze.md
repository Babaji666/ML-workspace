# C3 qualification freeze

Baseline at e7999ec with the existing 10,000-run synthetic TestClient fixture.
The raw capture is .cache/c3/baseline.json. Warm p95 in ms was 10.30 overview,
26.39 Explorer, 27.95 Registry, 10.30 experiment filter, 10.13 structured and
6.85 lexical. This retains the Registry 15 ms absolute target and known misses.

Scoped retrieval warm p95 ≤750 ms, valid-index cold p95 ≤2 s, 100 changed
documents ≤15 s on the primary workload, 768 MiB attributable private commit,
512 MiB vector sidecar including journals, one worker and two encoder threads.
Keep existing structured and lexical targets, four Explorer queries, no
Registry listing blob reads and 120 KiB gzip startup. Freeze orchestration-only
p95 ≤50 ms over 40 requests after five warmups. Use monotonic timers around
orchestration, separating channel service time and packet/trace costs. Measure
with a shared authority revision watch and real structured/lexical adapters.

Freeze 24 development and 24 held-out questions across disjoint source families.
No held-out ranking or score before owner-approved judgments and a pinned
configuration. Compare literal BM25 and qualified C2 FP32 where available.
Report Recall and nDCG at 3 and 10, complete independent evidence sets at
3/5/10, irrelevant token share, redundant token share and required span retention
under matched budgets. Require 100% expected clarification/abstention,
100% valid citations, zero unauthorized disclosures or token overruns and
zero loss of supported complete sets when all mandatory evidence fits.
Use synthetic rendered-token allowances of 2,048 and tighter boundaries.
Preserve original C1 and C2 evidence and refrain from any held-out retuning.
