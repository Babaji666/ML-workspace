# Stage 7.4e controlled R2 review

The accepted baseline is `f20782c`. The R1 production-diff check against `6f637da` was empty at R2 approval. The approved implementations are exact CSV processing (R2.1) and contract-compatible discovery queries (R2.2). The [R2.3–R2.5 designs](stage-74e-r2-designs.md) are separate approval items.

## Changes

- CSV profiling still streams every row and verifies digests before returning. Column state uses slots, whitespace-only cells avoid allocation through stripping, and finite extrema use direct comparisons. Strict comparisons keep the first representation on ties, including signed zero. Histogram bin selection and CSV decoding, quoting and framing are preserved.
- Explorer selects bounded page IDs before constructing expensive row evidence projections. Deep pages can select from the closer end after the exact count, then return the original sort order. The same transaction owns the count, ordered results and page metadata values. The output envelope and artifact access contract remain the same.
- Experiment counts are grouped in one pass for the selected experiments. Both the page and counts use the same read transaction.

## Verification evidence

The pre-change tests failed on per-cell minimum/maximum calls, Explorer VM work and experiment count VM work. The concurrent-insert consistency case passed the original and optimized code. The first page-first implementation used a leading CTE and the existing SQL trace counted only three leading SELECTs. The revised leading SELECT passes the unchanged four-query test. A 20-sample exploratory run of the initial projection still showed 44.67 ms deep-page p95. The near-tail regression then failed on the large skipped offset, and passed after nearer-end selection. The exploratory timing is retained separately from the final candidate.

The accepted-versus-candidate differential exercises BOM and multiline CSV, signed zero, Unicode whitespace, non-finite and mixed values, extreme histogram edges and adjacent floats. It also compares both seeded run distributions, newest and oldest pages, timestamp ties, exact metrics, empty pages, catalog totals, parent and dataset filters, model search and literal wildcard behavior. Its complete stable output is compared as bytes. The first differential fixture used an unquoted blank record that correctly failed width validation. The fixture now uses a quoted blank field to exercise the intended missing-value case.

Full Python passed **133 tests in 193.70 s** with archived fixture paths enabled. Playwright passed **76 tests in 2.8 minutes**. Both suites reported zero skips. The archived browser worker was rejected by the preflight. The concurrency test inserts between count and page and verifies the first response shares the earlier snapshot, followed by visibility on the subsequent read. Installed-wheel differential output matched SHA-256 `6655736d6c396dc165cc1d66b5c71748adbfe92f84e0e232fd68e7f8bdef1c4`. The base wheel verified and evaluated both qualified tree exports without scikit-learn. The ML-extra wheel trained and reran both reference families. Packaging matched 11 static files, five migrations and the updated Python modules. Separate installed-base archival checks preserved logical SQL and 10, 15 and 17 original blob hashes at schema 5 across rc6, pre-7.4 and 7.4 copies.

## Benchmark method

The accepted and candidate builds ran on the December 8 battery-mode host. R1's AC-era and post-soak blocks remain separate. Before and after each timed block, the harness recorded Balanced scheme, ACPI state, charge, processor load and available memory. The installed builds used copies of the same SHA-tagged disposable workspace and exact CSV fixtures. Headline mixed and discovery blocks use real loopback, 100 timing samples after warm-up. CSV cells use three timed samples after the same warm-up and report medians. SQL plans, additional worker attribution and retained-resource checks are separate runs. The small preliminary discovery run overlapped the A1 CSV block and used an earlier code revision. Exclude that projection pilot from final comparisons, and treat A1 CSV measurements as indicative. The isolated repeats control for this overlap. The initial suite watcher timed out before the baseline finished, and was restarted after the last baseline block. Packaging was also restarted after its wait for the suites timed out. The final timed candidate blocks ran after suites and wheel verification.

Ruff lint and format, Prettier, TypeScript, Vite, offline lock and installed dependency checks passed. Scientific checks included exact decision-tree classes and the existing 1e-12 absolute probability tolerance, signed-zero receipt identities, validation-only evidence, missing or damaged evidence states and reference logistic training and reruns. The Python suite also exercised malformed and oversize inputs, cross-origin guards, true loopback admission and disconnects. Playwright exercised keyboard, mobile, both themes and automated accessibility. Offline npm reported zero findings. The 32 exact Python advisory records were the December 6 cached PyPI responses. Live advisory refresh, human screen-reader review and Stage 6 independent installation and evaluation remain open.

## Mixed-load result

In the battery-mode repeat blocks, two-profile Explorer p95 was **230.77 and 354.73 ms** on accepted, and **247.41 and 252.26 ms** on candidate. The **100 ms** gate failed. The slower admitted profile completed in **40.37–59.64 s** on accepted and **27.95–28.19 s** on candidate. All admitted profiles returned successfully. Idle Explorer p95 was **4.04–4.96 ms** on accepted and **3.93–6.63 ms** on candidate. The candidate's **6.63 ms** block exceeds the matched observed upper bound. Treat both responsiveness criteria as open. Preserve the verified profile improvements and evaluate the separately scoped scheduling options only after owner approval.

## Discovery results

The original 10,000-run deep Explorer fixture passed the **32 ms** target in both candidate blocks. Across the two accepted and two candidate loopback blocks:

| Workload | Accepted p95 | Candidate p95 |
| --- | ---: | ---: |
| Deep Explorer, offset 9,950 | 67.46–177.93 ms | **18.18–19.20 ms** |
| Experiment catalog, original many-experiment fixture | 77.95–161.09 ms | **10.73–11.66 ms** |

The 10,000-run SQL replays measured a lower bound on VM work for each statement. The deep page statement went from **811,200 to 145,300** sampled instructions in both the many-experiment and single-large-experiment variants. Count remained **170,100** and normal nonempty Explorer requests retained four SELECTs. The many-experiment catalog page fell from **2,141,800 to 173,700** instructions. The single-large-experiment catalog page used more sampled work, **90,100 to 170,200**, while its observed p95 was 12.52 ms accepted and 9.68 ms candidate. Preserve that caveat for review. In the many-dataset fixture the version page replay stayed at **400,600** instructions because that query was outside the implementation change. Its elapsed time varied as well, which limits attribution of all wall-time gains to the code.

The near-tail path binds the smaller equivalent offset inside the same snapshot. The test at original offset 2,950 sees the candidate select a 50-row window from opposite offset 1 while returning the exact original order. Delayed concurrent writes, timestamp ties, archived behavior and full-precision values passed.

## CSV safety and initial wall-time results

The candidate full CSV matrix produced these profile medians against the initial accepted block.

| Fixture | Accepted | Candidate |
| --- | ---: | ---: |
| Tall mixed, 1 MiB | 291.13 ms | 134.90 ms |
| Tall mixed, 10 MiB | 2.980 s | 1.326 s |
| Tall mixed, exactly 100 MiB | 32.635 s | **13.331 s** |
| Wide 256 columns, 10 MiB | 1.752 s | 761.16 ms |
| Wide 256 columns, near 100 MiB | 16.221 s | 7.591 s |

The first candidate tall block missed the **11-second** gate. Small and wide samples stayed below the initial battery-mode accepted medians. Both CSV blocks accepted the exact-limit valid upload, preserved the fixture digests, and rejected late width and UTF-8 failures with no extra version or staged upload. The accepted profile baseline changed materially over the morning despite stable reported battery mode. The closest tall repeat and server-thread attribution below are the better controls for interpreting the size of the CSV improvement. Keep AC-era R1 bands separate.

## Worker attribution and focused cleanup

Run thread instrumentation separately from headline timings. The two CSV parse workers took 18.84 and 19.19 seconds of thread CPU on accepted and 13.08 and 13.62 seconds on candidate. Per-worker parse throughput rose from about 2.55 to 3.58–3.62 MiB/s by parse wall time. Peak RSS was 60.40 MB accepted and 60.78 MB candidate. The maximum sampled event-loop delay was 148.97 ms accepted and 54.81 ms candidate in these runs. The default limiter queue stayed at zero in sampled observations. Both profiles finished on both builds. These measurements support reduced parse work and leave the remaining mixed-load bottleneck unresolved. They do not exclude short queues between samples or establish the effect of any proposed scheduler.

The 60.016-second focused loopback check completed all three cycles. Each cycle exercised successful work, a late malformed import (422), client disconnect after a profile started, and return to idle. Started and ended profiles both totaled six. Each idle observation found zero staged uploads, queued operations and busy thread tokens. Private bytes stayed at 46.89–47.16 MB, with three Python threads and 200 handles. Live traced bytes increased by 4,022 bytes from the first to last sample (1,648,707 to 1,652,729). This is focused recovery evidence. The sustained near-limit and mixed-load resource qualification remains mandatory.

[Accepted phases](stage-74e-r2/accepted-phases.jsonl) · [Candidate phases](stage-74e-r2/candidate-phases.jsonl) · [Cleanup events](stage-74e-r2/cleanup.jsonl)

## Evidence map

- The original R1 baseline, raw files and frozen bands remain in [R1](stage-74e-r1.md). R2 uses the same measured fixture and records the later operating conditions separately.
- The [R2 raw records](stage-74e-r2/) retain each timed sample in request order, including slow values, and the [earlier projection pilot](stage-74e-r2/projection-pilot.jsonl). A denotes the accepted installed wheel. B denotes the candidate installed wheel. [Build identities](stage-74e-r2/build-identities.txt)
- Reproduce the loopback matrices with `scripts/measure_attribution.py` using `--workload mixed --blocks 1`, `--workload csv --samples 3` or `--workload discovery`. The measured power pairs are separate from SQL replays by distribution using `scripts/measure_discovery_sql.py` and from the mixed worker traces with `--instrument`. The focused cleanup uses `scripts/measure_retention.py --minutes 1 --cycles 3`.
- Isolated repeats generate exact fixtures through `write_fixture`, verify the import digest, and time a first request, five additional warm-ups and three measured requests per CSV operation. Idle repeats collect 100 measured requests. Generic loopback `cpu_seconds` is client CPU time. Independent worker phase samples provide server CPU attribution.

## Adjacent tall-profile repeat

A3 and B3 ran in fresh loopback processes after focused recovery completed. They used the same exact-limit fixture digest, and battery status was 1 in all boundary samples. The accepted median was **19.175 s** and the candidate median was **21.620 s**. The candidate first request took **13.163 s**, then each of the three measured warm requests took 21.324–21.773 s. Keep all samples. The earlier full matrix showed a lower candidate median, and the isolated repeat did not reproduce that wall-time improvement. The candidate missed the 11-second target in both blocks. Independent worker CPU measurements show reduced work in the instrumented concurrent workload. The available host snapshots do not explain the reversal in isolated wall time.

[Accepted tall samples](stage-74e-r2/A3-profile.jsonl) · [Candidate tall samples](stage-74e-r2/B3-profile.jsonl) · [Host snapshots](stage-74e-r2/pair-environment.txt)

## Adjacent small and wide repeat

The small and wide blocks reversed the build order after the tall repeat. Battery status stayed at 1 in the boundary readings. Medians are recorded for both profile and histogram requests.

| Fixture | Profile, accepted → candidate | Histogram, accepted → candidate |
| --- | ---: | ---: |
| Tall, 1 MiB | 181.66 → 226.40 ms | 114.19 → 119.08 ms |
| Tall, 10 MiB | 1,889.35 → 1,351.61 ms | 1,093.16 → 819.59 ms |
| Wide, 10 MiB | 996.68 → 774.46 ms | 142.39 → 143.98 ms |
| Wide, 104,857,371 bytes | 10,336.38 → 7,518.83 ms | 1,375.13 → 1,337.71 ms |

The repeat showed lower profiling medians for the 10 MiB tall and both wide fixtures. The 1 MiB profile and two histogram cells were slower than their adjacent accepted results, although all three were below the earlier battery-mode accepted block. The 1 MiB candidate profile varied from 134.90 to 226.40 ms. The original R1 bands from the earlier host period were not requalified. In the separate idle control, accepted p95 was **8.63 ms** and candidate p95 was **8.88 ms**. Both exceed the earlier December 8 idle band, and the candidate also exceeds its adjacent accepted control. Treat background-load equivalence as unverified even with the same ACPI state.

[Accepted repeats](stage-74e-r2/A4-small-wide.jsonl) · [Candidate repeats](stage-74e-r2/B4-small-wide.jsonl) · [Host snapshots](stage-74e-r2/small-wide-environment.txt)

## Acceptance and issue disposition

| Gate | Result |
| --- | --- |
| Tall profile median below 11 s | **Failed.** Candidate measured 13.331 s and 21.620 s. |
| Two-profile real-loopback Explorer p95 ≤100 ms | **Failed.** Candidate measured 247.41 and 252.26 ms. |
| Idle responsiveness within matched band | **Failed.** One main candidate block reached 6.63 ms above the matched 4.96 ms upper bound. The adjacent control was 8.88 ms candidate versus 8.63 ms accepted. |
| Small and wide precision and performance | **Exact output passed. Performance qualification remains open.** Most matched battery-mode measurements improved. Three adjacent cells were slower. Earlier R1 conditions were not reproduced. |
| Complete admitted work, no starvation observed and slower profile within the matched bound | **Passed in measured cells.** All admitted profiles completed. Candidate slower completions were 27.95–28.19 s versus 40.37–59.64 s accepted. |
| Cleanup and retention | **Focused check passed.** Final sustained qualification remains open. |
| Deep Explorer p95 ≤32 ms and four SELECTs with zero per-row artifact reads | **Passed.** Candidate deep p95 was 18.18–19.20 ms. |
| Repeatable catalog improvement beyond measured variation | **Passed on the original many-experiment fixture.** Candidate p95 was 10.73–11.66 ms. Retain the single-large-experiment VM-work caveat. |
| Scientific correctness, compatibility, integrity, accessibility and packaging | **Automated checks passed.** Live dependency advisories, human screen-reader testing and Stage 6 independent installation and evaluation remain open. |

The verified exact-processing and query changes are retained for review. S7-004 remains high priority and the [scheduling alternatives](stage-74e-r2-designs.md#r25-conditional-workload-scheduling-experiment) require separate approval. S7-003 and S7-005 remain open. S7-016 and S7-019 have measured remediation and await owner disposition. The [issue register](../ISSUES.md) retains all 19 entries. R2.3–R2.5 remain design-only. R3 and Stage 7.5 await separate approval.
