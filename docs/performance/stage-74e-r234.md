# Stage 7.4e R2.3 and R2.4 qualification

Start 1df9e5f on development/stage-7. The owner approved production implementation of the artifact and feature navigation changes, plus the disposable operating-envelope work in the [R2.5b.0 record](stage-74e-r25b0.md).

## Implementation and measured acceptance

| Check | Result |
| --- | --- |
| Compact detail with 10,000 unrelated registrations | 1,250 bytes compact, 1,191,205 bytes legacy. The SQL materialization spy observed only model.pkl on this compact fixture |
| Enabled dashboard detail requests | Run Detail, Compare, evidence and Q&A request the additive compact view. Run Detail uses separate existing charts, predictions, Playground and logs endpoints on demand |
| Artifact pages | Stable name order, default 50, maximum 100, exact totals and snapshot consistency with a concurrent writer. Other-run access rejected. Legacy full SDK/HTTP returned the full list |
| Artifact user journeys | Active run/page retained across Back, Forward and same-run Lineage. Verified content route, digest disclosure, preview close focus, delayed-page invalidation and retry behavior covered |
| Ordered forms | Actual Wine 13 fields plus synthetic 13, 64 and 256 fields. The synthetic cases qualify the interface only |
| Keyboard bound | Three interactions from the declared entry point to a named distant field or named invalid field, and three from the focused summary to its second error. Literal Tab/type/Enter keys totaled 29, 29 and 30 in the three synthetic fixtures |
| Draft and receipt invariants | Zero network requests for the local jump. Duplicate labels are disambiguated by exact name and ordinal. Input strings, signed zero/underflow, reset, sample recovery and recorded/computed identity remain covered |
| Visual and accessibility coverage | Light and dark, 1366 and 360, Playwright axe, keyboard and actual Chromium zoom 200% on the installed wheel. [Ordinary viewport captures](../images/stage-74e-r234/README.md) |

The API additions are documented in the [HTTP guide](../api.md), and controls in the [dashboard guide](../dashboard.md). The proof of 1,250 bytes is for the explicitly constructed stress test, and page-ready runs below use the trained tree stress copy.

## Red, fixes and final verification

The compact fixture first failed because the old detail had no artifact_count. The browser artifact journey failed before the server page existed. The synthetic jump failed before the combobox existed. The first green backend and artifact-focused browser runs passed their targeted suites.

A later full run exposed an obsolete single-error assertion after the new summary. The test now checks summary focus, per-field focus and the accessible error description without weakening the failure check. An injected paired read error was missed once, and the test now matches the exact endpoint path and requires the 503 response before checking recovery. The contrast matrix intermittently sampled a dark active navigation link at 4.22:1 during appearance changes. Removing interpolation on that single active state stabilizes both theme colors without changing navigation structure or tokens. The final browser suite passed those checks. The first screenshot attempt used an overly strict label locator, and an intermediate test command used an unsupported CLI port flag. Both were corrected and rerun against the final wheel.

- **Passed.** 135 Python tests in 95.58 seconds, including archived rc6 and pre-7.4, scientific and numerical parity, receipt identity, origin and malformed-body guards, cancellation, concurrency, and the existing four-SELECT Explorer budget with zero per-row blob reads. One pre-existing Starlette TestClient deprecation warning.
- **Passed.** 80 Playwright tests in 1.8 minutes with zero skips. Final build used the stage-worktree worker preflight and included all eight Run Detail tabs, Playwright accessibility, current and archived evidence states, stale responses and recovery.
- **Passed.** Ruff lint and format, Prettier, TypeScript and production build, offline lock consistency and installed dependency checks, npm offline with zero findings, plus 32 exact Python versions checked against the December 6 cached advisory responses without findings.
- **Passed.** Fresh offline source archive and installed base and ML wheels. Eleven static assets and five migration files matched source/sdist/wheel hashes. The ML extra trained and reran both reference families, and the base wheel verified both qualified tree exports without scikit-learn. Historical rc6, pre-7.4 and 7.4 copies retained schema 5, logical SQL and 10, 15 and 17 original blob hashes. The final installed browser capture verified the native 200% zoom and expected keyboard focus.
- **Open independent checks.** Human screen-reader and live advisory refresh, independent installation, Stage 6 participant evaluation and the larger retained-resource qualification. Automation covers exact shapes and local controls. It does not establish results on a second machine.

## Scope and instruction compliance

- Production work is limited to R2.3 and R2.4, bounded metadata/read contracts and the targeted contrast correction. The architecture image was used only in the scheduling proposal. No scheduler, database migration, dependency, model-qualification, shared sidebar structure or command palette changes are included.
- Destructive and stress work used disposable fixtures. The frozen measurement input database still matches SHA-256 84c0ba9b47714c3929657cd5d779c405b4a748042ab11066bc745159de4bd706. All 19 prior issues are retained along with the two findings from this checkpoint.
- The production worker is not qualified: the 11-second tall and idle gates remain open, battery matching is unavailable on the host during this experiment, and the 1 MiB result-cap incompatibility blocks approval of that cap. The separate [policy and experiment record](stage-74e-r25b0.md) contains observed wide/mixed timing, process lifecycle, limits and required checks.
- Local branch only. Main and the existing v0.2.0rc6 tag remain at e2efaf9. R2.5b production, R3, Stage 7.5 and independent Stage 6 evaluations remain under their existing approval boundaries.

## Installed browser transport and ready-time repeat

Six ordered observations per build and workload followed one warm-up in each of three blocks. The order was AB, BA, AB. Both builds used Chromium at 1366 px and disposable copies of the same trained tree with six real artifacts, with or without 10,000 extra synthetic registrations. Ready time covers navigation through the first visible artifact row. The 95th percentile is the maximum of six observations within a block. Boundary samples reported ACPI 2, thermal zone 44.05–45.05°C and differing CPU load.

| Workload | Accepted median range | Parallel candidate median range | Accepted p95 range | Parallel candidate p95 range |
| --- | ---: | ---: | ---: | ---: |
| Ordinary run | 86.25–97.17 ms | 87.44–104.92 ms | 103.51–111.97 ms | 110.07–116.41 ms |
| 10,000 unrelated registrations | 160.54–165.23 ms | 94.53–99.04 ms | 168.64–194.96 ms | 109.57–114.56 ms |

Stress transport fell from 1,243,165 bytes in one full request to 2,985 compact bytes plus 6,247 page bytes. The ordinary run uses 2,981 compact and 771 page bytes versus 3,165 accepted. Intermediate serial page loading added avoidable delay for ordinary workspaces. A delayed-shell regression first failed, then passed once the compact shell and active-tab page started independently. The final browser suite exercised Back, Forward, Lineage entry and delayed-page recovery after this change. The ordinary ready-time criterion remains open because two final p95 observations exceed the observed accepted upper band. The existing S7-017 entry records the residual overhead. Keep the earlier serial samples to show the latency difference.

[Intermediate serial ordered samples](stage-74e-r234/browser-serial.jsonl) · [Final parallel ordered samples](stage-74e-r234/browser-parallel.jsonl)
