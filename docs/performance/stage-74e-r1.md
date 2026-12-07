# Stage 7.4e R1 baseline

## Approval boundary

This record covers the baseline at `6f637da5bd746a6390577646df9168654bdc1aa0`. R1 is measurement and attribution. A local commit of this record and explicit owner approval are required before any production edit. New API surfaces, worker scheduling, persisted indexes and database policy require their own approval decisions.

The build under test is the installed base wheel `ml_workspace_local-0.2.0rc6-py3-none-any.whl` with SHA-256 `e4ac6fe59f832b9cf7a98b5ddb220173adaf8b0f825d8a76b267f029a0a35b0d`. All 38 packaged application, migration and static files matched the checkout and installed package byte for byte. The worker fingerprint is recorded separately from the public version. The frozen disposable input workspace database SHA-256 was `84c0ba9b47714c3929657cd5d779c405b4a748042ab11066bc745159de4bd706`. Each run copied that fixture before modification. CSV content hashes and byte lengths are recorded with each workload.

The host ran Windows 11 build 26300, CPython 3.12.10 and the Balanced power profile on an eight-core AMD Ryzen AI 7 350 with 16 logical processors and about 21.8 GiB visible memory. The ACPI battery driver reported external power at the initial snapshot. The [environment record](stage-74e-r1/environment.txt) lists dependency versions and the browser record identifies Node and Chromium. No deliberate OS file-cache flush was performed. Cold readings refer to the first request in the measured cell, not cold media. The host and workload are appropriate for local comparisons, with separate qualification needed for other machines and task sizes.

## Sampling and work accounting

- The interactive HTTP blocks record one first request, five warm-ups and 100 ordered samples per cell. Calculate median directly from these values and rank p95 at `ceil(0.95 × n)`. Mixed-load order reverses on the second block. Regular profile calls begin behind a client-side barrier. Worker-start confirmation and loop probes belong to the separate attribution runs.
- The expensive CSV cells use three timed observations after warm-up and report their maxima explicitly. Imports and rejection controls are single-shot workload observations. Larger sample sets are required before making a tail-latency claim for those paths.
- SQL plans, replay and VM instruction counts are collected separately from headline timing. The replay runs traced SQL on the same disposable data and does not include the HTTP handler or serialization. It attributes statement work without treating approximate VM instruction counts as physical I/O.
- Browser cold entries use a fresh context per tab. Response bytes and first ready timings come from actual requests. A separate sample reparses the same detail text to measure JavaScript decoding. Browser fixture names and extra artifact registrations are synthetic.
- The soak runs at a fixed cadence and samples after successful profile and inference calls, a malformed import, and a real socket disconnect while a profile is executing. Results distinguish Python live traced allocations, OS working set, private committed bytes, handles, thread counts, worker and queue counts, and staged files. Tracing and garbage collection are part of the soak method and its figures are not headline throughput.

## Observed mixed-load distributions

| Transport | Idle p95 | One concurrent profile p95 | Two concurrent profiles p95 |
| --- | ---: | ---: | ---: |
| Real loopback, first two blocks | 1.76–1.96 ms | 44.20–50.94 ms | 238.93–361.44 ms |
| In-process, first two blocks | 2.36–2.94 ms | 62.11–71.48 ms | 338.79–338.83 ms |

The first instrumented control batch gave Explorer p95 of 2.43 ms idle, 2.08 ms with two digest-only reads, and 303.10 ms with two CSV parsing jobs. Two full profiles in that batch gave 264.81 ms p95. Each parse-only worker spent approximately 12.7–13.1 CPU seconds over about 26 wall seconds. The loop probe recorded a maximum late tick of 195 ms during the full-profile pair. Two observed digest-only checks took roughly 88 ms each and showed little effect on Explorer. This supports concurrent Python CSV work as a main contributor. It leaves room for runnable-thread delay, event-loop scheduling and ancillary activity, and does not quantify interpreter lock share.

## Proposed response to measured costs

1. Review a small, exact profile-loop improvement first where column classification and repeated numeric handling are measured. Compare a same-stream hash/parser only if the redundant byte read contributes enough. Retain complete byte validation and never emit a result until the digest, CSV parser and statistics checks succeed.
2. Review dedicated, bounded profile admission if the mixed target remains unmet. An async gate before thread submission can bound queued work. A dedicated thread lane addresses contention for shared executor slots. A separately qualified process can isolate Python execution, at the cost of process startup, memory, cancellation coordination and path transfer. Neither alternative is approved for implementation in R1. Use current request and storage contracts as the comparison.
3. Review an additive compact detail representation and paged artifact listing together. The compact representation should retain exact identity, counts and bounded named evidence references. Page from the existing indexed artifact keys and preserve verified content URLs. The old full-detail endpoints and SDK behavior stay supported.
4. Review SQL query shape before persistence changes. Prototype projecting only page-selected run IDs where semantics can be proven equivalent, and evaluate experiment count aggregation against the existing correlated expression. A persistent index or cursor requires its own review.
5. Review keyboard jump and error navigation for large feature forms. Maintain recorded-versus-computed evidence, exact typed inputs, backend validation and focus on the applicable field. Treat synthetic field counts as interaction workloads rather than model qualification.


## CSV, discovery and browser baselines

| CSV fixture | Import | Profile median | Histogram median |
| --- | ---: | ---: | ---: |
| Tall mixed, 10 MiB | 205 ms | 1.25 s | 751 ms |
| Tall mixed, exactly 100 MiB | 1.66 s | 12.37 s | 7.42 s |
| Wide, 256 columns, 10 MiB | 153 ms | 675 ms | 94 ms |
| Wide, 256 columns, 104,857,371 bytes | 1.19 s | 6.72 s | 916 ms |

For the tall fixture the histogram column has differing finite values and exercises exact bin counting. The wide histogram column is constant, so its cost reflects that path. On this profile, cell count and composition matter alongside byte count. In the controlled CPU samples, the numerical and mixed-text cases share byte length and shape. Their profiles identify the per-cell observer as a major cost region. Keep the existing exact missing, non-finite, type, constant and range semantics in any R2 revision.

Late row-width errors in tall and wide files and late invalid UTF-8 all returned HTTP 422. Rejections took roughly 1.61–1.76 seconds and left neither a new dataset version nor staged uploads. The exact 100 MiB import succeeded. The extra byte was refused, with no extra version. See the raw fixture hashes and exact histogram outputs for evidence.

| Synthetic runs | First page p95 | Deep page p95 | Broad search p95 | Experiments p95 |
| ---: | ---: | ---: | ---: | ---: |
| 200 | 3.69–4.01 ms | See raw pairs | See raw pairs | See raw pairs |
| 1,000 | 5.94–6.28 ms | See raw pairs | See raw pairs | See raw pairs |
| 10,000 | 23.68–24.56 ms | 38.10–39.07 ms | 29.98–30.11 ms | 44.99–45.60 ms |

The repeated many-experiment baseline reproduced increased depth and catalog costs. Absolute latency was lower than the accepted 7.4e timing on this run. Keep the historical series separate and compare future changes in matched blocks. The experiment-count cost is sensitive to distribution. The supplemental many-dataset and single-large-experiment fixture avoids treating a quick one-dataset catalog as evidence for the 10,000-dataset case. An artificial SQLite exclusive writer held the database around 201 ms and produced 219–251 ms read responses. The pure profile workload has no such writer, and a verified parsing-only control reproduced the symptom. SQLite lock waits can cause similar latency under writes, while the controlled evidence points to a different main source for the profile-pair workload.

All eight directly opened Run Detail tabs received **3,165 bytes** with the original six entries and **1,273,165 bytes** with 10,000 additional synthetic entries. This held at 360 and 1366 px across four blocks. Separately instrumented parse p95 was about **0.10 ms** versus **1.90 ms**. Ready observations ranged from **84–153 ms** versus **127–199 ms**. Ready tracks the selected tab and basic mounted state, with explicit headings on applicable pages. These are exploratory browser signals, with transfer size carrying the stronger causal evidence.

The artifact journey reached page two by keyboard with focus retained. Browser Back preserved the run but reopened page one. On 13-, 64- and 256-field forms, traversing to the 80% position took 10, 51 and 204 Tab presses. A late invalid value received focus on submission, other values survived correction and the layouts stayed within viewport width. Chromium automation timings do not approximate how long a person takes for 204 key presses. Review an error-summary and field-jump design separately from global sidebar changes.



## Attribution results

| Question | Control and result | Interpretation |
| --- | --- | --- |
| Shared executor saturation | In the instrumented repeat with a working route hook, Explorer worker-start p95 rose from **0.10 ms** idle to **2.02 ms** with one profile and **6.22 ms** with two. The sampler saw at most three borrowed tokens and zero queued tasks. Explorer p95 reached **368.96 ms** and maximum event-loop probe lateness was **228.85 ms** during two profiles. | There is a small runnable-worker delay. The sampled limiter does not show capacity saturation, and that worker-start delay cannot account for the observed HTTP tail by itself. |
| Python work and disk | Parsing-only reproduced the slowdown. Two digest-only scans left Explorer close to idle. In the 111 one-second host-counter samples, total physical disk queue had median about **0.02** and maximum **0.12**. At equal 5.2 MB inputs and 1.2 million observed cells, uninstrumented numeric and mixed-text controls were both around **0.6 s**. cProfile identifies the per-cell observer and the scan loop as major regions. | Python profiling work is the leading identified contributor on this host and warm-cache workload. Exceptions on text are not the sole explanation. The instrumented idle and mixed cells shared a process lifetime peak working set of about 60.34 MB, with end-of-cell private bytes moving from 45.74 MB idle to 46.07 MB for two profiles. This does not show a large transient resident-memory change in that block. Global disk counters leave cold-media impact open. The data do not quantify interpreter lock share or prove the cause of every outlier. |
| SQLite | The forced exclusive-lock control produced a comparable wall delay with an explicit writer. In normal profiling and the parsing-only control there was no deliberate writer. At 10,000 runs, replay of the ordered page statement took roughly **16 ms first page** and **25–27 ms deep page**. Count was about **3 ms** and attached values were cheap on that fixture. | Sorting and projecting page rows are confirmed costs in the large discovery query. The separate forced-lock probe confirms lock exposure under writes. It does not account for the slowdown reproduced by the read-only parser. |
| Catalogs | The 10,000-experiment SQL replay required at least **2.14 million VM instructions** for the page statement and about **14–15 ms** in the traced replay. The exact count statement required about **50,000** VM instructions. The many-dataset fixture's deep version page reached **31.67–35.79 ms p95**. The one-large-experiment catalog was only **4.47 ms p95**. | Data distribution changes catalog cost. Measure and preserve correlated run-count semantics while considering page-first projection. |
| Ordinary intermittent latency | Three fresh same-build blocks per transport put ordinary Wine comparison warm p95 at **3.67–4.08 ms loopback** and **4.57–4.84 ms in-process**. Every sample reproduced three disagreements. First requests were **23.93–31.46 ms** across transports. | The earlier **25 ms warm** outlier did not recur in these blocks. It remains an open issue, separate from the reproduced mixed workload. |

The first two instrumented attempts captured valid phase, event-loop and limiter data, but the call hook did not recognize the FastAPI and Starlette wrapped endpoint. Exclude those runs from worker-start reporting only. The third instrumented run unwraps the nested dispatch and records 106 Explorer worker starts per cell. The raw first two attempts remain available. No latency sample was removed solely for being slow. The early controls and browser/CSV blocks share the host with the separate low-duty-cycle soak. The post-soak HTTP repeats isolate benchmark overlap. The host power transition requires separate bands for the two measurement periods.

## Proposed R2 acceptance gates for owner review

| Area | Proposed deterministic gate | Proposed performance decision |
| --- | --- | --- |
| Mixed responsiveness | Verify accepted responses or an explicitly approved overload policy. All admitted work finishes or releases correctly on disconnect, with no starved operation or unexpected source of work. | Target **≤100 ms real-loopback Explorer p95** in the reproduced two-profile cell on this host, with idle within the frozen repeatability band. Actual two-profile completion and total CPU must be reported alongside it. Require the slower profile to complete within the upper bound of its matched power-mode baseline. Verify power at the beginning and end of every comparison block. A candidate may not trade responsiveness for heavy-job starvation. |
| Profile CPU | Diff exact summaries, counts and edges on the baseline corpus. Check failure after a late invalid record and digest damage. No result escapes before the required verification is complete. Preserve non-finite counts in mixed columns and exact numeric edge handling. | Aim below **11 seconds median** for the 100 MiB tall fixture on this host, with wide and small fixtures within the observed baseline band. Attribute the improvement to measured work. This target is for planning and requires owner approval with the final bands. |
| Artifacts | Approximate initial design is an additive page capped at **50 items by default**. The compact dashboard record carries zero unrelated artifact entries. Counts, stable paging, needed evidence links, full-detail legacy responses and verified downloads remain correct. | The 10,000-extra-artifact scenario should return a compact detail payload within **32 KiB** for this fixture. Compare browser ready time with its own observed band, and report payload separately. |
| Discovery | Exactly four nonempty Explorer SELECTs and zero per-row blob accesses. Same sorted IDs, exact totals, filter semantics, timestamp ties and full-precision values. For catalogs, preserve independent request limits and run counts. | With the 10,000-run original distribution, target **≤32 ms deep-page p95** and avoid regressions outside the 200/1,000-run baseline bands. The many-experiment and many-dataset variants must be reported separately. |
| Memory | No leaked staged files, handles, worker slots or queued jobs after idle. Reproduce the full minimum-duration workload and preserve the same success, failure and disconnect phases. | Compare comparable post-idle windows. Stay within baseline variation for private committed bytes and live allocations, or attribute a small bounded increase and get approval. Full-duration and short-run peak results are separate. |
| Large forms | Direct accessible navigation to a named distant field or error in at most **five keyboard actions** once the input area is in focus. Preserve exact input identities, labels, keyboard focus, model evidence and all pre-existing values. | Stay within the agreed viewport and edit-to-frame bands with ordinary forms. Compare the scripted journeys and a separate human accessibility walkthrough. |

These UX numbers are proposed local gates, not universal service-level promises. Approve the numeric targets and which noisy cells need more repetitions before editing production. Keep the existing 25 ms ordinary Wine **warm** trigger separate.

## Remediation order and verification

1. Approve the baseline and a narrowly scoped profile CPU fix, then write a failing work-count or semantic regression before making it. Repeat the two-profile mixed control. If the target is still missed, return with explicit admission and worker-lifecycle options.
2. Approve query-shape corrections for deep Explorer and the experiment catalog. Validate exact count/page snapshots against concurrent writes. Area-specific index experiments may use disposable copies, with persistent indexes and cursor API changes requiring separate approval.
3. Review the compact detail and artifact paging design independently. Capture all eight tab dependencies first. Add red network-size and page-bound tests before adopting it.
4. Review accessible field navigation and context retention. Maintain the architecture and connected-workspace decisions in their own issue entries, with no automatic deferral.

Before a production fix, capture each red test and sign off the baseline record. Following approved implementation, run the full Python and Playwright suites, both themes and screen sizes, keyboard and screen-reader review where available, Ruff, Prettier, TypeScript and production build. Check numeric eligibility, exact outcomes and receipts, held-out protection, schema and archived workspace hashes, existing API and CLI behavior, corruption and cancellation, resource limits, the four-query Explorer gate, dependency auditing under the freeze and installed base/ML wheels. R1 performed harness and environment validation. Running R3 as final qualification requires separate approval.

## Completed soak and repeatability bands

The December 7 loopback soak completed **20 cycles over 1,800.093 seconds**. Each cycle exercised a successful profile and prediction, a malformed import, a disconnect after the server entered profile execution, and an idle sample. At the last sample all 40 profiles had finished, with zero queued work, zero borrowed worker tokens and zero staged upload files. Across the 20 idle samples all those counts returned to zero. Idle RSS sampled **59.12–60.02 MB**, private memory **47.05–48.08 MB** and live traced Python allocations **1,645,782–1,672,166 bytes**. OS thread counts from the periodic sidecar include active intervals. Application idle samples consistently recorded three Python threads and 199–200 handles. Traced live allocations rose by **26,384 bytes** from first to last sample, while working set stayed within the stated band. This qualifies the observed interval and leaves longer or heavier retention behavior open. [Soak events](stage-74e-r1/soak.jsonl) · [Process samples](stage-74e-r1/soak-os.jsonl)

The power sidecar reported ACPI status 2 early and status 1 in the final five samples, first observed at **20:02:02 IST**. The post-soak repetitions ran after that transition. Their measured durations were materially different. ACPI state was not continuously sampled during those repeats, so the record treats them as a separate measurement period and does not attribute the difference solely to power. Compare candidates in matched power and background-load conditions and record those conditions per block. See the [first loopback](stage-74e-r1/mixed-loopback.jsonl), [first in-process](stage-74e-r1/mixed-inproc.jsonl), [post-soak loopback](stage-74e-r1/quiet-loopback.jsonl), and [post-soak in-process](stage-74e-r1/quiet-inproc.jsonl) records.

| Period and transport | Idle Explorer p95 | One profile p95 | Two profiles p95 | Slower profile in two-job cell |
| --- | ---: | ---: | ---: | ---: |
| Initial loopback | 1.76–1.96 ms | 44.20–50.94 ms | 238.93–361.44 ms | 26.41–26.57 s |
| Initial in-process | 2.36–2.94 ms | 62.11–71.48 ms | 338.79–338.83 ms | 25.87–25.96 s |
| Post-soak loopback | 6.03–6.19 ms | 96.04–101.22 ms | 220.50–248.70 ms | 59.02–60.17 s |
| Post-soak in-process | 7.60–7.92 ms | 117.95–154.49 ms | 281.38–394.92 ms | 56.65–63.80 s |

The two CSV blocks give these ranges of observed medians. The raw files contain the smaller-cell samples, exact histogram edges, per-bin counts, fixture hashes, rejects and work boundaries. These are observed repeatability ranges rather than statistical confidence intervals. [CSV baseline](stage-74e-r1/csv.jsonl) · [Independent CSV repeat](stage-74e-r1/csv-repeat.jsonl)

| Fixture | Profile median band | Histogram median band |
| --- | ---: | ---: |
| Tall mixed, 10 MiB | 1.246–1.252 s | 751–753 ms |
| Tall mixed, 100 MiB | 12.367–12.431 s | 7.392–7.419 s |
| Wide, 10 MiB | 675–680 ms | 94–94 ms at whole-ms precision |
| Wide, 104,857,371 bytes | 6.721–6.789 s | 916–920 ms |

Known limits are the warm filesystem attribution, short independent block counts, synthetic artifact and wide form fixtures, and the single timed long soak. The late portion of the wide repeat also has [OS samples](stage-74e-r1/wide-os.jsonl). Human screen-reader and independent evaluation remain open. The register preserves each unresolved issue and required owner decision. R1 exercised and linted the measurement tooling, checked named-file Git scope and compared the installed wheel against the frozen code. R2 and R3 remain at their approval gates.

[Raw evidence directory](stage-74e-r1/) · [Issue register](../ISSUES.md)
