# Batch 7 integrated qualification · 2026-12-18

**Decision — hold release and owner refresh.** Bounded implementation
has ended. This checkpoint records a partial qualification. No change
to production code, data format, owner services or capability policy.

## Candidate and reproducibility

Development/stage-7 commit c7f82ed41dbc81627a53175922148476b861c5d3,
tree f8c62cefec5c3ed53aa7ba019236df3f6d838a4d. Clean tracked source
exported with git archive. Untracked AUDIT.md and Docker draft excluded.
Offline uv 0.13.6 built sdist then wheel from archive. SHA-256 follows.

| Object | Digest |
|---|---|
| Git zip | 929b35e9a133f467548e77e74b0718b4ac71fb893b5b2d383a7330109988f87c |
| 0.2.0rc7.dev1 sdist | 9e1479e7986005ae576a9c03f5e27e3d2ec4fa9862a3a9fd117df4b08996b0fc |
| Candidate wheel | 103e8029c116ac22ae62f43cd56b0056e804c319a1c2aa35e48220009b632a54 |
| RC6 tester wheel | b971e1f6a6ddf43023f7b5ebf26646dd05f49ccb3ec451bac28f9b0aa1b02f32 |
| Frontend input | 61dff388837e3b12a1d3f58aea4e8d34d73799bd5fc7a7a51e3f0efcb100e55a |

Local evidence under .cache/stab-batch7. See build.txt, env.txt,
manifest.json (inputs, locks, configuration, migrations, module and asset
hashes), base-freeze.txt, effective.json, roundtrip.txt and pool/.
Windows 11 build 26300, Python 3.12.10, SQLite 3.49.1, Node 26.13.0.
Offline wheel-only installation into a new venv, existing dependency
directory via .pth. Benchmark scripts also used an exact wheel extraction.
No fresh dependency install. uv pip check on the isolated directory
reported four missing packages because it did not follow the borrowed
directory. pip absent. Base uv check passed. count.py validated active
requirements for 33 effective distributions, verify.py checked direct
and optional versions. Standalone installer and live advisory review open.
No managed build manifest, so the build API correctly reports unavailable.
Never use this test runtime as an owner slot.

## Scientific evidence

See inventory.json, tests.xml, workers.xml, exact.txt and browser.json.
The original [crosswalk](stabilization-batch1-crosswalk.md) retains prior
evidence and dependencies. Batch 1 covers terminal reconciliation and
evidence clarity, 2 navigation, 3 provenance, 4 Studio and 5 charts.
Use the S8-001 and runtime freeze checkpoints for historical scope.
Each primary disposition counts once. Overlapping dependencies still
share underlying work. 34 resolved within verified scope, 27 partially
addressed, 10 blocked, 7 deferred with rationale, 3 unverified,
1 superseded and 1 duplicate, spanning 38 UX, 10 AUD and 35 historical
records. Scoped resolution never implies live acceptance.

Python collected 421, excluded 78 by explicit fixture/name policy
(suite.py, inventory.json, including training, model and sandbox paths).
343 unique passed, zero remaining failures, skips, xfails or xpasses.
Initial collection lacked the repository scripts import. After path
correction 334 passed and nine worker tests failed. The custom wrapper
ran pytest at import during Windows spawn. A truncated parameter selector
also failed collection. Standard python -m pytest on profile_worker and
Studio crash recovery passed all 15, including the nine. Six repeats
do not increase coverage. Preserve tests.txt, python.txt and retry.txt.
Use the standard launcher for worker tests.

test_first_slice, discovery, comparison, studio_comparison, c3_science,
intelligence_packet and run_identity cover immutable snapshots, tracking,
exact label types, ordered membership, metric eligibility and deltas,
missing paired evidence, refusal, failed/cancelled states, citations,
corruption, oversized records, unauthorized scope and replacement at open.
Seeded profile/histogram digest matches Batch 6C across 100 synthetic
cases. Malformed upload controls passed. Archived Wine prediction and
disagreement UI exercised recorded data. Registry metadata and synthetic
traversal are scoped. No proof of current fitted tree path, probability
parity at 1e-12 or actual rerun parity at 1e-9. Preserve historic results,
logistic refusal, Stage 10D adverse 0/3 and external holdout separation.

## Browser acceptance

137 collected, 124 unique executed, 121 passed, 3 failed, 13 excluded,
zero skips or expected failures. b1 through b4 logs retain all attempts.
35 Studio checks, then 72/76, 12/15 and 2/2. Deduplicate by test name
and source. Standard training seed prohibited. Disposable Studio,
archived RC6 tester and Stage 7.4e Wine copies plus synthetic history,
failure and changed split fixtures used. No synthetic scores are real
measurements. First history retry lacked complete metric bindings.
Supplying fixture split, manifest, source and both scores restored it.
Prediction formatting passed with archived prediction rows. Stale exact
checkbox names updated in test-only 1ba95f7 after observing Accuracy
and Loss. Raw keys, exact matching, missing/zero checks preserved.

- Both 360 px maintenance cases failed. geometry.txt independently
  reproduced focused Inspecting right edge 340.97 vs viewport 327 px
  immediately and after 500 ms. Fix focus visibility after label growth
  under separate UI approval, then repeat both themes and keyboard flows.
- Stage 7 validation context timed out on RC6 without predictions.
  The complete journey reaches Playground. Recheck with a qualified
  recorded fixture and approved runtime. Remains inconclusive.
- Original slider contrast adverse observation retained. Four synthetic
  contrast sweeps passed, as did PNG, keyboard, Back, compact navigation,
  CSS zoom and three terminal refresh checks. No native zoom, screen
  reader, usability pilot, independent browser or comprehensive WCAG claim.
- Ruff lint passed. Format failed at tests/test_api_contracts.py:85,
  accepted exception still outstanding before STAB-11 closure. TypeScript,
  final Prettier and Vite passed. Five tracked PowerShell entry scripts
  parsed. CLI restart, ownership, busy port, shutdown and disposable
  owner-switch tests passed. No real managed service switch.

## Performance

Same laptop, synthetic workloads. Pool probe ACLineStatus 0 at both ends.
Other power states, scheduling and storage cache uncontrolled. No direct
causal comparison with earlier AC observations. TestClient first call,
five warm-ups and 40 timed calls unless script specifies otherwise.
Raw samples in registry.txt, dense/sparse A1/A2 JSON, list.txt, scale.txt,
run.txt, tall.txt, c3/results.json and pool/results.json.

| Gate | Result and disposition |
|---|---|
| AUD-006 dense Registry p95 15 ms | Failed 43.18 and 45.35 ms. Sparse 11.00 and 7.50 only. Two SELECTs, no blob path. Dense CPU 1.19–1.20 s per 40. Both migrations remain rejected. |
| S7-016 10k deep 32 ms | Failed 40.32 ms at offset 9950, scale first 55.75 and search 67.62. Alternate seed deep 41.69. Keep earlier scoped passes. Four statements, no blob path, median count 10.72 and page 13.44 ms on limit 10. |
| AUD-008 / S7-004 two profiles 100 ms | Failed 314.74 ms tall and 160.77 wide. Tall idle 7.64, one 102.76, import plus profile 158.23. Both tall jobs finished around 42.05 s. |
| S7-005 tall under 11 s | Single instrumented observation missed at 21.80 s with 19.80 CPU seconds parsing. Original median remains unqualified. Wide 5.59 s, 5.27 CPU seconds, sampled private increment 548864 bytes, exact 30941-byte output. |
| S7-003 retention | Inconclusive. Tall private bytes 54.6 MB idle, 55.7 after pair and 160.8 after import. Zero active, waiting and borrowed at cell ends. No sustained soak. |
| Pooling and orchestration | 20 SELECTs, 12 reads, 3508 bytes, packet p95 16.68 ms. Orchestration passed 37.11/50 ms. Replay and stale revision controls passed. |
| Frontend | 115.91/120 kB gzip Vite. Laboratory absent initially, one deferred chunk, 4681 bytes local gzip level 6. All 14 assets matched rebuilt, packaged and served bytes. |

S7-011 intermittent causes, S7-017 broader transfer, S7-019 additional
catalog bands and S7-020 worker activation remain open. Training contention
unmeasured. No rejected migrations, caching or scheduling changes.

**Decision proposal for separate approval.** Compare current inline
profiling with the existing inactive bounded worker on disposable copies.
Require a single accountable reservation until confirmed exit, bounded
queue or explicit refusal policy, cancellation and restart reconciliation.
Test idle, one, two, profile plus import and interrupted jobs under matched
power. Require identical responses, no starvation, original p95, cleanup
and memory gates. No activation without a separately reviewed admission
contract. Keep Registry remediation separate.

## Release boundaries

RC6 tester copy opened with archived RC6, installed candidate, then RC6.
All 10 tables unchanged including 3 runs, rerun mapping, 13 artifacts,
10 blob sizes and hashes, workspace configuration, schema 5, integrity
and foreign keys. RC6 missing predictions stayed unavailable. Initial
OpenAPI byte check differed only in status enum order. Sorting that one
set matched the 6C and 7 documents exactly. See verify.txt, inspect.txt
and roundtrip.py. No live workspace read or restore.

Owner procedure only after fresh approval and passing gates, from this
checkout with verified managed slot paths in $candidate and $previous.

1. Inspect using scripts/Start-OwnerReview.ps1 -Action Inspect. Verify
   branch, frozen refs, port 8010 process identity, lock, expected prior
   slot, configuration and backend/frontend fingerprints. Leave 8000
   untouched. Refuse uncertain ownership or unexpected baseline drift.
2. Quiesce writes under owner control. Capture a consistent SQLite backup
   and matching immutable blob and configuration copy. Verify the recorded
   13/3/1/21 baseline against the owner's manifest, row and reference
   inventory, integrity, FK checks and all bytes. Rehearse on copies first.
3. With separately approved managed builds and preserved settings run
   scripts/Start-OwnerReview.ps1 -Action Refresh -Runtime $candidate -RollbackRuntime $previous
   and inspect health, build identity, read-only navigation and evidence.
   Do not supply a new Models setting. No training or activation.
4. On failure verify automatic rollback first. If candidate remains the
   confirmed running slot and rollback is authorized, use
   scripts/Start-OwnerReview.ps1 -Action Refresh -Runtime $previous -RollbackRuntime $candidate
   then Inspect again. Stop on any identity or data mismatch. No blind
   process termination, live database replacement or tag reset.

Self-review, 100/100 rubric weight sampled. Initial 7.55 to 8.15/10.
Functional 8 (incomplete journey), science 8 to 9 (archived pair checks
and synthetic identity controls, independent evaluation open), security
8 (negative controls, isolation and advisory gates open), recovery 7 to 8
(worker reruns and copy rollback, no owner trial), testing 7 to 9
(fixture repair, exclusions retained), architecture 9 (bounded existing
contracts, shared scheduling unresolved), performance 4 (failed gates),
compatibility 8 to 9 (RC6 and OpenAPI, borrowed environment), UX 6
(clipped focus, human checks), documentation 7 to 9 (manifest, crosswalk
and handoff, local evidence only). No independent validation.

Next owner decision is a narrow mobile correction and recorded journey
requalification plus separate performance-policy triage. Keep runtime
freeze, independent review requirements and release hold.
