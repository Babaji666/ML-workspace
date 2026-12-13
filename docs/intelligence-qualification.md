# Workspace Intelligence qualification freeze — 2026-12-10

Before production edits, 215a0b3, Windows 11 build 26300, Ryzen AI 7 350,
16 logical processors, 23.29 GiB visible, NVMe, Python 3.12.10, SQLite 3.49.1.
scripts/measure_intelligence.py fixes 40 topics, 1,000 experiments, 10% failures,
one registered artifact per success, no blob hydration. 100/1,000 smoke,
10,000 primary and 100,000 stress runs. Same TestClient, first request
(process cache cold, OS cache uncontrolled), five warmups then 40 nearest-rank
samples. Baseline cold/warm p95 ms for overview 7.67/5.11, runs 12.15/12.20,
models 11.15/12.64, filtered experiments 4.65/5.12. Investigate >20% and >2 ms
warm increase. Keep 15 ms Registry target, prior small-load failures, four
Explorer queries, zero per-row or Registry listing blob reads and all 31 issues.

Frozen experiment search judgments in judgments(): even topics development,
odd topics held out, 200 queries each, five relevant IDs per topic/series,
binary relevance independent of rank. Two word orders and case variation.
Measure macro Recall@10 >=.90, Precision@5 >=.70, MRR@10 and nDCG@10 >=.85
on these subsets only. Separately require exact fixture outcomes on completed,
failed, dataset usage, incompatible pairs, missing artifacts, ties, best without
scope, unknown questions, duplicate names, Unicode, adversarial content,
cross-workspace and stale citations. 100% factual and citation support and
required abstentions, zero unsupported claims, unauthorized effects or stale returns.
No semantic evaluation. Primary structured and lexical cold <=500/750 ms,
warm p95 <=100/250 ms. 100 changed documents <=2 s. <=128 MiB extra private
commit, <=512 MiB sidecar budget, <=1% idle indexing core. Interactive local
budgets keep simple answers fast and bound work on a shared laptop.

Design: authorize typed read-only projections on the current workspace. Bind
field citations to authoritative revisions. Reopen by recomputing. Never interpret
retrieved text. Parameterized literal FTS, scoped metadata only, transactionally
reconcile derived rows, validate hits again, pause on training, discard corrupt
cache. No changes to schema 5. Verify wheel and disposable rollback before review.

## Candidate results — 2026-12-13

The installed application candidate is `4881089`. Measurements below cover its
backend, which is identical to `8169081`. Later application commits changed
only frontend loading and search-control presentation.

| Primary workload | Observed | Gate |
| --- | ---: | ---: |
| Structured query, cold p95 | 10.41 ms | ≤500 ms |
| Lexical search, cold p95 | 191.39 ms | ≤750 ms |
| Structured query, warm p95 | 14.27 ms | ≤100 ms |
| Lexical search, warm p95 | 11.58 ms | ≤250 ms |
| Index reconciliation after 100 changes | 133.96 ms | ≤2 s |
| Sampled incremental private commit | 17.09 MiB | ≤128 MiB |
| SQLite main and temporary pages | 10.66 MiB | ≤512 MiB |
| Observed idle indexing CPU | 0% of one core | ≤1% |

Recall@10, Precision@5, MRR@10 and nDCG@10 each measured 1.00 on both
200-query synthetic partitions. The corpus exercises exact metadata relevance.
It does not establish accuracy on arbitrary natural-language requests.

The approved stress fixture contains 100,000 indexed documents across 52,084
runs. Cold search completed in 3.11 seconds and reconciliation after 100
additions took 0.91 seconds. The exploratory fixture with 100,000 **runs**
contains about 191,000 documents and returned unavailable when the bounded
initial index build timed out. The five-second limit remains in force.

The Registry's 15 ms absolute target remains open. Matched p95 measurements
were 42.34 and 43.44 ms (baseline) and 35.61 and 31.38 ms (candidate).
A separate candidate measurement reached 46.01 ms. These results preserve
the existing failure and show no repeatable candidate increase in the paired
control. No thresholds were relaxed.

The rollback rehearsal used a fresh offline install and disposable data.
It exercised structured queries, FTS5 search, citation revalidation and
Laboratory refusal with inherited qualification settings. Twelve served asset
hashes matched. Schema 5 and both synthetic datasets survived
`9205ff2 → 4881089 → 9205ff2`. Recovery tests cover interrupted publication,
stale and deleted evidence, cache corruption, concurrent readers, training
pause, cross-workspace citation refusal and missing FTS5.

Local evidence lives under `.cache/stage10/`, including the baseline and
paired timing JSON, held-out and stress measurements, browser screenshots,
test logs and `wheel-release/rollback-evidence.json`. The initial browser
failures remain in the logs. Route-level loading restored the startup bundle
to 117,606 gzip bytes, within the 120 KiB limit. The query field now uses the
shared search shape and focus ring in both themes.

Verification completed with 263 passing Python tests (one upstream
deprecation warning), 95 passing Chromium tests, and clean Ruff, Prettier,
TypeScript production build and offline dependency checks. No skipped tests
were reported by either suite. Accessibility qualification covers the
automated contrast and keyboard checks in both themes at the tested widths.
