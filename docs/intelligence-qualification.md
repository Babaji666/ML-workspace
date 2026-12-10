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
