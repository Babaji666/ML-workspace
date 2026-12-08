# Stage 7.4e inactive worker and focused UX qualification

Work started from accepted `4b00aa0` on `development/stage-7`. The owner approved the focused artifact and Playground refinements, an inactive packaged Windows worker, exact CSV experiments and a read-only Dataset Inspector design. The production profile scheduler, profile observer, routes, SQLite schema 5 and historical evidence remain under the accepted contracts. The worker design and candidate-only resource terms are in the [architecture decision](../decisions/008-inactive-profile-worker.md). The new wide-profile finding is S7-022 in the [22-issue register](../ISSUES.md). [Dataset Inspector proposal](stage-74e-dataset-inspector.md).

## Captures from installed wheels

Each link opens a normal viewport capture from a disposable workspace containing a trained reference Wine run. The 58 registered artifacts include 52 synthetic registrations of verified fixture content in the disposable copy. The same baseline workspace was copied for before and after. The other captures record actual focus, exact field values or explicit error responses in the local browser. The dark and light themes use the existing dashboard tokens.

| Theme and width | Before | After |
| --- | --- | --- |
| Light, 1366 px | [Artifacts](../images/stage-74e-worker-ui/before-light-1366-artifacts.png) · [Playground](../images/stage-74e-worker-ui/before-light-1366-playground.png) | [Artifacts and digest](../images/stage-74e-worker-ui/after-light-1366-artifact-page-digest.png) · [Both pagers](../images/stage-74e-worker-ui/after-light-1366-pagination.png) · [Playground inputs](../images/stage-74e-worker-ui/after-light-1366-playground.png) |
| Dark, 1366 px | [Artifacts](../images/stage-74e-worker-ui/before-dark-1366-artifacts.png) · [Playground](../images/stage-74e-worker-ui/before-dark-1366-playground.png) | [Artifacts and digest](../images/stage-74e-worker-ui/after-dark-1366-artifact-page-digest.png) · [Feature search](../images/stage-74e-worker-ui/after-dark-1366-feature-search.png) · [Computed result](../images/stage-74e-worker-ui/after-dark-1366-computed.png) |
| Light, 360 px | [Artifacts](../images/stage-74e-worker-ui/before-light-360-artifacts.png) · [Playground](../images/stage-74e-worker-ui/before-light-360-playground.png) | [Artifacts and digest](../images/stage-74e-worker-ui/after-light-360-artifact-page-digest.png) · [Feature search](../images/stage-74e-worker-ui/after-light-360-feature-search.png) · [Computed result](../images/stage-74e-worker-ui/after-light-360-computed.png) |
| Dark, 360 px | [Artifacts](../images/stage-74e-worker-ui/before-dark-360-artifacts.png) · [Playground](../images/stage-74e-worker-ui/before-dark-360-playground.png) | [Artifact page](../images/stage-74e-worker-ui/after-dark-360-pagination.png) · [Edited fields and errors](../images/stage-74e-worker-ui/after-dark-360-error-navigation.png) · [Sample recovery](../images/stage-74e-worker-ui/after-dark-360-sample-recovery.png) |

[Prediction actions at 360 px](../images/stage-74e-worker-ui/after-dark-360-result-action.png) and [the reached computed result](../images/stage-74e-worker-ui/after-dark-360-computed.png) show the explicit focus journey. The new action brought keyboard focus to the named result region only when invoked. The installed capture verified the exact 1366 × 900 and 360 × 900 viewport dimensions for all 68 screenshots.

## Test-first and initial verification

- The new browser regressions failed on the accepted build because there was no top pager and no overall edited-feature count. On the first refinement build, the targeted artifact paging, scoped requests, Back and Forward, old response rejection and light Playground workflows passed. Full Chromium found two dark mode contrast failures on the jump button. It used a link style with a native button background. The fix uses the existing themed button surface. An existing browser test expected generic numeric advice for a missing field. The test now distinguishes a required empty field from an invalid finite-decimal spelling and checks both descriptions. No numerical validation was relaxed.
- The initial worker tests failed to collect with the candidate module absent. The Windows lifecycle tests then exposed a normal pipe closure incorrectly surfaced as an integrity failure. The supervisor uses the Windows-aware wait interface and still rejects a second completion. The explicit orphan test failed before scoped recovery was added. Focused worker tests passed 13/13.
- The first full Python invocation recorded 140 passed and six candidate-fixture failures. Its 1 GiB test process budget included the long-lived pytest parent's private bytes after other large-input tests. Worker tests now provision additional trial headroom relative to the measured parent while retaining explicit refusal tests. The worker's resource policy and operating-envelope bounds were unchanged by the test correction.
- The first installed-wheel verifier used the previous wheel's hardcoded path and correctly failed the static asset digest comparison. Repointing it to the wheel under test verified 11 static files and five migrations against source and sdist, plus the inactive worker/spill source bytes. Both reference families trained and reran in the ML wheel. Qualified decision trees evaluated in the base wheel with no scikit-learn. Archived rc6, pre-7.4 and 7.4 copies preserved schema 5, logical SQL and 10, 15 and 17 original blob hashes, respectively.
- The first external-power retention attempt completed four exact pairs before the candidate refused a memory reservation during concurrent suite activity. A repeat without the full suites reached 47 exact pairs over 447.344 seconds of continuous samples, then stopped on another resource refusal. Both attempts fall short of the continuous time gate. The refusals demonstrate that the conservative experimental policy can reject near-limit otherwise valid work on this host. Preserve these records independently of subsequent runs.

## Ordinary artifact readiness

Four alternating pairs of 20 timed observations per build compared the accepted compact dashboard with the focused UI build, separately for direct navigation and activation from an already-loaded run tab. All 320 navigations used external power and the same six-artifact reference run on disposable copies. Each block warmed up before timing. Direct navigation measured first-row DOM arrival from document start. The tab measurement starts before clicking Artifacts on the ready shell and includes browser automation dispatch. Neither timing is a user study or a React-only profiler.

| Path | Accepted compact first-row p95, ms | Refined UI first-row p95, ms | Body bytes per observation |
| --- | --- | --- | --- |
| Direct navigation | 91.1 / 84.6 / 97.7 / 84.7 | 96.1 / 82.7 / 89.0 / 89.3 | 3,752 on each build, two existing bounded responses |
| In-app tab | 63.1 / 59.6 / 58.9 / 57.5 | 61.8 / 59.8 / 57.8 / 59.6 | 771 on each build, one artifact page response |

Direct pairs varied in both directions. In-app p95 remained within the observed external-power control band. Every timed page mounted the same six rows. All 32 timed-block focus probes restored focus to the preview trigger, and the request checks ruled out a hidden full-detail read. The earlier battery-mode comparison used a different baseline and cannot be closed by these external-power comparisons. The approved ordinary readiness gate remains open. The findings justify preserving parallel compact requests and pagination.

[Ordered browser observations](stage-74e-worker-ui/artifact-readiness.jsonl).

## Verified build, lifecycle and parity

- The final source and installed-wheel verification passed. Python completed **149 tests in 96.70 s**, including archives, numerical and data-integrity regressions, the four-query Explorer budget and 14 focused worker tests. One existing Starlette test-client deprecation warning was reported. Chromium completed **80 tests in 1.7 min**, including axe in both themes, mobile and desktop, retained input strings, signed-zero receipt identity, Explorer requests and keyboard navigation. The separate installed-wheel UI capture used native Chromium 200% zoom and verified field focus and artifact paging. Synthetic 13-, 64- and 256-field forms reached named fields and named errors in three interactions. Actual literal keystrokes, including Tab and Enter, were 29, 29 and 30, respectively.
- The TypeScript/Vite production build, Prettier, Ruff, the locked Python resolution, installed dependency metadata checks and offline npm audit passed. The npm audit reported zero vulnerabilities using available local data. Fresh advisory refresh and human screen-reader qualification remain open.
- The final wheel built from the offline source archive. The unchanged installed Python resource candidate uses the same bytes as the source. Both the base and ML installations passed their fresh recorded evidence, asset and historical checks, including the three archived schema-5 workspace copies.
- The final wheel SHA-256 was `383c407a8f25810ad1bdce10653a408a6f644ee4b84fa72019637516347468af`. The installed profile worker source SHA-256 was `5e508d66337eeca5d976ffb1173c022cf9c7e03402cd4d1e64ca3fec97c6d77e`. Isolated Python imported the checkout rerun worker with source digest `646e93d0ceb40232e7f2e6bd6bc16cbbc5b3f61805b58b0a263f59639bd2081d`. The default installed API import did not import the candidate module. Development build version still reports 0.2.0rc6, tracked as S7-010.
- The installed candidate re-created the maximum-width fixture's previously recorded **626,019,156-byte** HTTP body with matching SHA-256. It used 796 column names of 131,072 decoded characters. One full candidate run took 7.996 s, including process orchestration, stream verification and consumption. The browser suite was also active. This is parity evidence rather than an isolation benchmark or a new maximum supported size.
- The spill writer hit genuine kernel ENOSPC in a private 128 KiB tmpfs mounted in an isolated WSL mount namespace. It removed the 131,072-byte partial file and left the mount empty. The first launcher failed due command quoting. The second did not have the app's Python dependencies inside WSL, so the final probe loaded the identical standalone spill writer source directly. This qualifies the actual writer failure and test cleanup without filling the user's Windows drive. Native Windows constrained-volume recovery remains a separate qualification check.
- Real Windows worker tests covered failed startup, hung execution, failed process, terminate and join, stale and duplicate completion, wrong digest, path replacement under a pinned handle, abandoned response lease, and restart ownership. A simulated elapsed-clock jump rejected a ready-but-late reply. A whole-machine suspend/resume exercise was not performed.

## Packaged worker over real loopback

An isolated installed-wheel harness exercised the candidate behind a test-only adapter. The existing production route remains active by default. Each mixed cell measured 100 Explorer requests, and each solo median used three full HTTP requests. Both builds ran on external power. The ACPI zone proxy decreased three degrees between the start of the first block and the second block's start. The pair qualifies the measured mixed target, while idle equivalence and broad attribution require repeats under independently matched conditions.

| Workload | Current endpoint | Packaged candidate | Outcome |
| --- | ---: | ---: | --- |
| Idle Explorer p95 | 3.24 ms | 3.69 ms | One pair, matched idle band still open |
| Two tall profiles, Explorer p95 | 155.98 ms | **4.41 ms** | Both candidate profiles completed HTTP 200 in 11.17 and 11.20 s. A third request returned 503 and Retry-After 1 |
| Tall profile plus wide import, Explorer p95 | 91.00 ms | **8.53 ms** | Both candidate operations completed 200. Profile 13.23 s and import 2.31 s |
| Near-cap solo tall profile, median | 13.276 s | 12.989 s | Both missed the <11 s target |

On both power settings the candidate produced the same solo and mixed tall response bytes and the same 2,096,186-byte wide response as the existing endpoint. An early socket disconnect retained the admitted work until completion. A second real socket stopped reading a much larger response after receiving headers. The worker had exited, while the separate transfer lease remained active. Closing that socket released the transfer lease and removed its spill. There were zero candidate result files after shutdown.

[Ordered external-power loopback observations](stage-74e-worker-ui/loopback.jsonl) · [large-result parity record](stage-74e-worker-ui/large-result.jsonl).

### Separate battery repeat

| Workload | Current endpoint | Packaged candidate | Outcome |
| --- | ---: | ---: | --- |
| Idle Explorer p95 | 8.98 ms | 9.94 ms | Idle band still open |
| Two tall profiles, Explorer p95 | 175.39 ms | **6.13 ms** | Both completed HTTP 200 in 21.47 and 21.71 s. The third request returned 503 and Retry-After 1 |
| Tall profile plus wide import, Explorer p95 | 117.36 ms | **11.76 ms** | Both completed HTTP 200. Profile 22.41 s and import 3.59 s |
| Near-cap solo tall profile, median | 21.147 s | 21.810 s | Both missed the <11 s target |

The battery repeat used the same 100-query cells and three solo runs. ACPI rose from approximately 39°C to 44°C across the repeat. These observations qualify the measured ≤100 ms mixed target once with both jobs complete. They do not establish a stable idle or tall latency benefit. [Ordered battery loopback observations](stage-74e-worker-ui/battery-loopback.jsonl).

## Exact CSV experiment

This experiment inlined the current per-cell state machine to remove a Python method call. It retained Python's CSV reader, numerical conversion, signed-zero tie behavior and statistics. Alternate exact comparisons included whole-input hashing and response encoding. On external power, the near-100 MiB tall median improved from **13.371 s to 12.412 s** (about 7%). The separate 16 MiB wide median moved from **1.208 s to 1.267 s** with only two observations per variant. The wide, tall and edge outputs each matched byte-for-byte. The edge case exercised Unicode, non-finites, subnormals, signed zeros, mixed data and quoted multiline cells. The unchanged import validator rejected the late-invalid CSV, and both profile implementations failed with the same width error. The tall target remains below 11 s. No production parser change is proposed on this evidence. [Raw CSV experiment](stage-74e-worker-ui/inline-csv.jsonl).

## Continuous retention and fault recovery

The third installed-candidate attempt completed **136 paired cycles in 1,901.282 seconds** on the same 104,857,371-byte fixture. All 272 full responses matched the exact 30,941-byte reference. Thirteen deliberately wrong snapshot digests were rejected, and thirteen abandoned response streams returned transfer leases and removed their scratch files. There were no memory admission refusals in this attempt, and the supervisor finished with no surviving scratch session. The two earlier resource refusals remain part of the qualification record.

The memory observer recorded **1,900.391 uninterrupted seconds** across 1,888 samples. The longest interval between samples was 1.031 s. The host switched from external power to battery partway through. The following rows keep the AC and battery samples separate. One paired cycle spans the transfer between them. The overall continuous run clears 30 minutes and 20 pairs. Neither individual power segment lasted 30 minutes.

| Continuous power segment | Sample coverage | Completed pairs entirely in segment | Peak simultaneous private bytes | First / last 60 two-worker sample medians |
| --- | ---: | ---: | ---: | ---: |
| External power | 268.922 s | 29 | 123.47 MB | 121.26 / 122.64 MB |
| Battery | 1,630.453 s | 106 | 123.73 MB | 122.60 / 122.93 MB |

Sampled parent private memory ranged from 40.68 to 42.90 MB. These are observed OS counters. They do not replace an allocator bound or establish concurrent memory limits for two escaping-heavy results. The candidate remains inactive with resource-fit and hard-deadline decisions open. [First attempt](stage-74e-worker-ui/first-soak.jsonl) · [Second attempt](stage-74e-worker-ui/second-soak.jsonl) · [Final soak and fault records](stage-74e-worker-ui/packaged-soak.jsonl).

## Review status

| Gate | Status |
| --- | --- |
| Full regression suites, a11y automation, production build, installed base/ML and archives | Pass on the tested host. Live advisory refresh and human screen-reader testing remain open |
| Profile transport, bounded overload, exact bytes, admitted work and verified cleanup | Pass in the two measured operating cells and in the continuous retention run |
| Mixed Explorer p95 ≤100 ms, both profiles admitted and completed | Pass on external power and battery in their separate measured cells |
| At least 30 continuous minutes and 20 completed pairs | Pass overall across the power transition, with separate power-state statistics |
| Tall profile <11 s | Failed in both power cells. The exact inline CSV experiment also missed |
| Accepted ordinary artifact readiness and matched idle bands | Open. The external-power UI repeat stayed within the control upper bound. Earlier battery artifact failures and the idle evidence remain unresolved |
| Genuine disk exhaustion and machine suspend | Kernel ENOSPC passed in controlled WSL scratch. Native Windows volume exhaustion and whole-machine suspend/resume were unavailable |
| Production integration and activation | Awaiting separate approval of resource reservations, deadlines, operational recovery and matched acceptance bands |

No activation, production parser change, Dataset Inspector implementation, R3 or Stage 7.5 work is included. Main and the peeled rc6 tag remain at `e2efaf9`. The frozen test source database retained SHA-256 `84c0ba9b47714c3929657cd5d779c405b4a748042ab11066bc745159de4bd706`. Stage 6 independent installation and participant evaluation remain open.
