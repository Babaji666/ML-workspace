# Project checkpoints

## 2026-11-22 · Dashboard audit fixes

First-use guidance requires a successful zero-run overview. Missing snapshots offer one error and a link to the library. Missing comparison inputs offer one retry at the affected side and withhold score differences. Direct-file help uses the address printed by the server. Vite strips the help before serving HTML, including before React mounts.

Regression specification: `93629a1`. Fix commits: `d7aeb53` (overview), `7c7e6c2` (missing records), `44362c4` (startup). Five targeted checks failed on the original behavior. Final verification passed 17 Playwright tests, the TypeScript production build, 42 Python tests with one test-client deprecation warning, and Prettier. All 11 wheel assets matched the production build by relative path and SHA-256. HTTP startup emitted zero browser console errors.

## Current handoff

Stages 1–5 are complete. The CLI, SDK and bundled browser dashboard share one local workspace. Start with the [dashboard guide](dashboard.md) to inspect a model, its training data and its evaluation. The [scientific charts guide](scientific-charts.md) covers the Stage 5 extension and its separately runnable Iris example.

- **Stage 6.** Failed-run log recovery is implemented. The next checkpoint is an independent installation on a second machine and a timed pilot of the tasks in the [evaluation protocol](evaluation.md).
- **Release and evaluation.** Install the package on a second machine, run the documented clean-start workflow and pilot the comparison study. Public distribution and any claims about improved student outcomes depend on that evidence.
- **Stage 7 dashboard maintenance.** Stages 7.2 and 7.3 were accepted. The consolidated dashboard maintenance checkpoint is ready for owner review. [Maintenance acceptance](#2026-12-07--stage-7273-dashboard-maintenance).

See the [development plan](development-plan.md) for stage scope and [contributor guide](../CONTRIBUTING.md) for the update workflow.

## History

| Checkpoint | Delivered | Evidence and limitations |
| --- | --- | --- |
| Stage 1 · Scope and architecture | Defined the CSV and scikit-learn workflow, local installation model, and incremental delivery plan. | [Development plan](development-plan.md), [foundation decision](decisions/001-local-foundation.md). Workflow friction remains a hypothesis to evaluate. |
| Stage 2 · Tracking foundation | Added workspace initialization, exact CSV snapshots, linked runs, metrics, and readback. | 15 tests passed at the checkpoint. The owner retrieved a completed run and verified one stored blob with no unreferenced blobs during the smoke test. [First-run guide](first-run.md) |
| Stage 3 · Real training | Added CSV profiles, artifacts, and a two-model Wine example using one dataset and split. | 17 tests passed at the checkpoint. The training test reloaded its own fitted models and recomputed validation macro-F1. A later read-only status check found two completed Wine runs in the owner's workspace. End-to-end retraining remains Stage 4. [Training guide](classification.md) |
| Documentation baseline · 2026-11-21 | Established the documentation index, maintenance rules, architecture, API reference, runbook, and evaluation protocol. | Verified local links and heading anchors across 12 Markdown files. Verified all 12 method and path pairs and their success codes against generated OpenAPI. [Repository index](../README.md) |

### Stage 4 · 2026-11-21

Established the local Git baseline at `6f29b48`. Added CLI and SDK comparison, a local rerun command, and a SQLite migration for parent run IDs. [Usage guide](comparison-and-rerun.md) and [decision record](decisions/002-supported-reruns.md).

- The full pytest suite passed 24 tests with one existing Starlette deprecation warning. CLI tests restarted the API before retraining both classifiers, checked the original records, and detected a deliberately altered accuracy score. Regression tests cover changed or overlapping splits, different targets, incomplete evaluation metadata, dependency preflight and invalid parent links.
- On a temporary copy of the owner's existing workspace, both original Wine runs reproduced validation accuracy and macro-F1 with absolute error 0. The tree classified three fewer validation rows correctly than logistic regression. The copy passed storage verification with 12 blobs and zero orphans.
- Ruff lint and formatting checks passed. Local link targets resolved across 14 Markdown files, and all 13 documented HTTP operations matched the generated OpenAPI paths and methods.
- Verification applies to these two CPU recipes on this setup. The dashboard, release and independent evaluation remain future stages.

### Stage 5 · 2026-11-21

Delivered the local browser dashboard. From the explorer a user can import and profile a CSV, inspect the configuration and files behind a trained model, compare two evaluations, run a supported Wine recipe again and follow the new parent/child relationship. The health panels, next steps and local Q&A use the saved records. See the [usage guide](dashboard.md), [API contract](api.md) and [architecture decision](decisions/003-local-dashboard.md).

- **Automated checks.** The full Python suite passed 30 tests. Four Playwright workflows passed against a real local API, including a deliberate split mismatch, a checked artifact download, an actual fit, CSV quality flags, contextual Q&A and narrow-screen navigation. Ruff, Prettier and the TypeScript production build passed. The test harness emitted upstream Starlette/httpx and Node deprecation warnings.
- **Distribution check.** Installed the built wheel and ML extra in a separate Python environment on the development laptop. All seven packaged web assets matched the production build byte for byte. The installed dashboard opened a copy of an older three-run workspace, repeated the logistic regression fit, and reported absolute errors of zero for validation accuracy and macro-F1. Chromium recorded zero page errors and zero off-origin HTTP requests during that workflow.
- **Local readback.** Opened the original workspace after a verified backup. Startup applied the existing metadata migration from version 2 to 3. Read back three completed runs, both dataset versions and eight artifacts. Storage verification found eight intact blobs and zero orphans. The application kept the test reruns in disposable copies.
- **Documentation and visual review.** Checked method, path and success status for all 19 documented HTTP operations against OpenAPI. Verified 75 local links and heading anchors across 16 Markdown files. Reviewed the desktop and phone layouts. Evidence of cross-machine reproducibility or a workflow advantage over existing tools remains a Stage 6 deliverable.

### Dashboard startup recovery · 2026-11-21

Reproduced connection refusal on port 8000 after the earlier background server exited. The earlier startup log showed a successful bind. The reason for the exit remains unknown. Started a detached, loopback-only process against the existing workspace and opened the dashboard in the browser. The run explorer displayed all three completed runs and reported a connected API. Documented how to restart from a user-controlled PowerShell window and why the source HTML appears blank when opened directly. [Dashboard guide](dashboard.md)

## Adding the next entry

Add a dated entry with the checkpoint name, delivered behavior, links to affected references, verification commands and results, open limitations, and the next action. Include a commit or release reference when available. Keep private run IDs and datasets out of this log.

## 2026-11-21 · Optional scientific views and dashboard navigation

- **Delivered.** The home screen shows activity, health and next actions. Charts open on request. Keyboard search, persistent themes and a collapsible sidebar work throughout the dashboard. A selectable lineage map and reproducibility record connect input snapshots, settings, model files and reruns. Compatible pairs offer fixed-scale score bars. Numeric snapshots offer exact histogram counts. Runs with a measured history offer synchronized plots, zoom and pan, series and metric controls, keyboard inspection and PNG export.
- **Verification.** 32 Python tests and 11 Playwright tests passed, including 9 browser workflows and 2 history-format tests. The production TypeScript/Vite build, Ruff and Prettier passed. The entry JavaScript measured 96.81 kB gzipped. The chart renderer loaded only on demand. A 360-pixel browser check covered the history view and its controls.
- **Installed package.** A wheel built from a clean source distribution contained all 11 current static files with identical hashes. A fresh Python environment served the dashboard and a dedicated Iris example recorded 20 measured epochs from 90 training rows and 30 validation rows, reserving 30 test rows. Final validation accuracy was 0.80. The installed dashboard displayed linked loss and accuracy at the same epoch and exported a PNG in browser verification.
- **Boundaries and next work.** Older records display their saved scalar scores. Training traces require the documented history artifact. A compatible comparison describes a measured difference under the recorded protocol. Machine-to-machine installation, participant evaluation and live training telemetry remain separate work. The next planned checkpoint is Stage 6 failed-training log capture. [Chart guide](scientific-charts.md) and [decision record](decisions/004-optional-scientific-views.md)

## 2026-11-21 · Stage 6 failed-run recovery and release candidate

A failed fit now retains its training exception and final status together. The browser, CLI and SDK can retrieve messages after the server restarts. Directly opening the dashboard source file provides a local launch link. [Run log recovery](run-logs.md) and [operations runbook](operations.md).

- **Regression checks.** `python -m pytest -q` passed 34 tests. `npm --prefix frontend run test:browser` passed 13 tests, including 11 browser workflows and two history-format tests. The suite exercises failures in primary Wine training and rerun paths, restart recovery and retry semantics. On a disposable restored workspace, both an archived baseline and a child produced by the previous wheel reproduced with zero score error. Ruff, Prettier and the production TypeScript build passed.
- **Safety checks.** Both local workspaces had a complete, checksum-matched backup. Upgrading restored copies from SQLite schema 3 to 4 preserved all existing run records. SQLite integrity and foreign-key checks passed. Storage verification found eight and six referenced files respectively, with zero orphans. The locked Python dependencies, packages resolved in the separate wheel installation, and the frontend dependency tree reported zero known vulnerabilities on this date. The Python test client still emits an upstream deprecation warning.
- **Release scope.** `0.2.0rc1` is a local release candidate. The next evidence needed is a clean installation by another person on a second machine and a timed student pilot. The [evaluation protocol](evaluation.md) includes second-machine installation steps and a pilot scoring sheet specification. The source archive includes the examples, guides and frontend sources. The runtime wheel includes the dashboard and its 11 verified static files. All 22 documented endpoint methods, paths and success statuses matched the release OpenAPI contract.

## 2026-11-22 · Validate CSV uploads before publishing blobs

The import path validates the closed temporary file before linking its exact bytes into storage. All nine malformed CSV fixtures retained their audited HTTP 422 messages, created zero versions and left zero unreferenced or temporary files. The regression run before implementation had ten failures (nine rejections and a parser exception) and three passing safeguards. The tests also cover the streaming limit at 100 MiB plus one byte, continued access to an existing shared blob and detection of the exact orphan after an actual deferred SQLite commit failure. [Data flow](architecture.md#data-and-request-flow)

Verification: 42 pytest tests passed with one upstream warning. Repository-wide Ruff lint passed. The three changed Python files passed the formatter check. Repository-wide formatting reported one existing blank-line issue in the Python example in `docs/run-logs.md`. Existing orphaned files remain available for inspection through the storage integrity check.

## 2026-11-22 · Release candidate 0.2.0rc2

The pending CSV validation fix and run-log documentation formatting are included. The wheel installation example points to rc2. A clean production build normalized line endings in the packaged HTML and third-party notices. All 11 wheel assets matched the production build by relative path and SHA-256.

On Windows with Python 3.12.14, 42 Python tests passed with one Starlette test-client deprecation warning. Ruff lint and formatting passed, 17 Playwright tests passed, and the production TypeScript/Vite build and Prettier passed. The wheel and source archive were built from a clean checkout. A fresh environment installed the wheel with the ML extra, initialized and served an isolated workspace, and trained both Wine classifiers. Using **Rerun locally** on logistic regression produced absolute errors of 0 for validation accuracy and 0 for macro-F1 on the original 36 validation rows (tolerance 1e-9). The personal workspace integrity check verified eight stored files with zero unreferenced files after backup.

This is a same-machine release check. The next checkpoint is an independent installation and student workflow pilot using the [evaluation protocol](evaluation.md).

## 2026-11-22 · Open audit risks tested against rc2

Added regressions in [the browser/API suite](../frontend/e2e/workspace-audit.spec.ts) and [the storage suite](../tests/test_storage_audit.py). Two simultaneous direct rerun POSTs produced one completed child and one HTTP 409. A further POST during the active rerun also received 409 with a busy message. Double-clicking Save snapshot produced one version. After a simulated lost response to an already committed upload, the dashboard retried with the same multipart operation_id (UUID v4), yielding one version. A 200-run experiment passed full-ID search, status-filter pagination reset, and newest/oldest checks.

Three expectations failed before fixes. Storage verification stops at the first missing or damaged referenced file, so cumulative damage and orphan files cannot all be identified in one check. The disposable copy retained identical paths and bytes across each inspection, and the original fixture remained intact. Chromium Tab navigation left the import dialog's DOM focus boundary. Escape independently closed the dialog and restored focus. With a dataset name entered and no file selected, the disabled Save button gave no file-selection message.

The full suites reported 42 Python tests passing, one failing and one existing warning, and 22 Playwright tests passing with two failing. Ruff lint, Ruff formatting and Prettier passed. Product fixes await a separate decision.


## 2026-11-22 · Read-only storage integrity report

Every completed scan returns a sorted inventory with counts. Unreferenced published content and temporary uploads are warnings (HTTP 200, CLI exit 0). Any missing or damaged referenced file yields the full report (HTTP 409, CLI exit 1). An unreadable database or filesystem yields an incomplete scan (HTTP 500). The CLI, SDK, OpenAPI and dashboard preserve the distinction. See the [contract](api.md#storage-integrity-report) and [recovery steps](operations.md#reading-a-storage-check).

The existing cumulative-damage test passed with all original assertions intact. New coverage found two examples per category alongside a healthy reference and verified identical workspace paths and bytes after inspection. Removing the test database produced HTTP 500 without recreating it. The orphan-only commit-failure test now asserts HTTP 200, the exact orphan digest, zero verified files, warning status, all counts and empty remaining lists. Three healthy-response assertions also check the expanded exact body.

Verification on the rebuilt dashboard: 44 Python tests passed with one upstream Starlette warning. Ruff lint and formatting passed (44 formatted files). Playwright passed 23 tests, including the new storage dialog test. The TypeScript/Vite production build and Prettier passed.

### Outstanding failures

- Import dialog keyboard navigation: Tab can leave the dialog's focus boundary.
- Import dialog empty selection: attempting Save without a CSV gives no guidance.

Both browser failures were recorded in the preceding audit. Next action: address these import-dialog regressions separately.

## 2026-11-22 · Workspace dialog accessibility

The Import CSV and Check storage integrity dialogs use the native modal to keep background controls inert. Tab and Shift+Tab now wrap between the first and last available dialog controls. Escape closes either idle dialog and returns focus to its launcher. Save snapshot stays disabled before a CSV is selected and has visible guidance linked through its accessible description. Selecting a file removes that guidance.

Before implementation, the two updated regression tests failed on their assertions for forward Tab wrapping and visible CSV guidance. The targeted run reported two failures without a test timeout. After rebuilding, all 25 Chromium tests passed, including the existing Escape regression. The TypeScript/Vite production build and Prettier passed. Python validation reported 44 tests passed with one upstream Starlette deprecation warning.


## 2026-11-22 · Release candidate 0.2.0rc3

This release includes the read-only storage report (`99a870c`) and workspace dialog fixes (`312eb7e`). An older server can continue returning a two-field storage result while it serves the updated dashboard. The dialog now shows the available counts and asks the user to restart for the full report. An unexpected response produces a visible error. The compatibility regression reproduced the missing report before implementation and passed afterward. A Chromium check against the already-running server on port 8000 showed the older report with zero page errors.

The [README](../README.md#windows-release-candidate-installation) and [evaluation handoff](evaluation.md#second-machine-installation-and-pilot-handoff) document the rc3 wheel and source archive, Python 3.12 setup, non-administrator PowerShell, and recovery from launcher and port errors. The first clean Windows checkout exposed CRLF differences in five Prettier inputs and two packaged files. Checkout rules now pin the formatting inputs to LF, and the packaged files match the clean build (`f2a84e3`).

Verification from a clean checkout on Windows with Python 3.12.10 passed 44 Python tests, Ruff lint and formatting, 26 Playwright tests, the TypeScript/Vite build and Prettier. The existing Starlette and Node deprecation warnings were present. All 11 static assets in the wheel matched the production build by relative path and SHA-256.

A fresh non-administrator install used `py -3.12 -m venv` and pip with `--no-cache-dir` and the ML extra. The freeze was saved, pip reported no broken requirements, and the installed server ran on a spare loopback port. The packaged dashboard showed a healthy storage report with all four categories. The Wine script from the unpacked source fitted both baselines. Using **Rerun locally** on logistic regression returned absolute errors of **0 for validation accuracy** and **0 for validation macro-F1** on 36 validation rows at tolerance `1e-9`.

This was a same-machine installation rehearsal. The second-machine install and student workflow pilot remain the next evaluation checkpoint.


## 2026-11-22 · Occupied port startup

`mlw serve` binds its loopback socket before creating the app or printing startup messages, then passes the same socket to Uvicorn. An occupied port yields one plain error on standard error and exits with code 1. The subprocess regression holds a live listener and checks the exit code and both output streams. Before the fix it failed because the startup URL was printed. See the [operations guide](operations.md#troubleshooting) for the alternate-port command.

Verification passed 45 Python tests with one Starlette deprecation warning, both Ruff checks, 26 Playwright tests, the TypeScript/Vite build, and Prettier.


## 2026-11-22 · Windows checkout line endings

The repository uses LF for text, CRLF for Windows batch scripts, and byte-preserving attributes for binary formats. The policy is in `ac2e6c4`. The renormalization preview and commit `aa75038` changed only `src/ml_workspace/static/third-party-notices.txt`. From `aa75038` onward, its packaged bytes use LF and its SHA-256 is `133e71d3411f2d6274e9e25b5621f2216f95efa39435b90fcac8938d45f81a64`. The original rc3 CRLF notice hash `b88a6a7622478843c6c8588bee59ce1d496e82454f32d85189e6c5bf884d16ab` remains a historical record for the tagged release. The tag still points to `6162de0`.

A fresh Windows clone with `core.autocrlf=true` passed 45 Python tests with one Starlette deprecation warning, both Ruff checks, 26 Playwright tests, the TypeScript/Vite build and Prettier. The clone stayed clean after the build. A wheel built from its source archive matched all 11 production assets by path and SHA-256. The other ten assets also matched the tagged rc3 bytes.

## 2026-11-22 · Quiet server shutdown

Uvicorn still performs its normal shutdown on a console interrupt. If it replays the interrupt as `KeyboardInterrupt`, the CLI exits with code 0 and closes the listener in a finally block. A real Windows Ctrl+Break test waits for the health endpoint before sending the event. A separate check through the installed `mlw.exe` printed the normal shutdown lines and exited 0. The monkeypatch tests cover socket closure after both the interrupt and a propagated runtime error. The occupied-port regression still requires the exact single-line error and empty standard output.

The shutdown changes passed 48 Python tests with one Starlette deprecation warning. Both Ruff checks passed.

## 2026-11-22 · Explorer pagination and timestamp ties

The original 200-run browser check failed in 13 of 30 instrumented repetitions. In every failure, Next page issued an offset-10 request, then a new offset-0 request used the same query, sort and status. Eleven timelines showed rows 11–20 before rows 1–10 returned. The other two reset before page two was observed. No failure logged a browser console message. The search debounce scheduled a page reset on mount even though the initial query was already active. The explorer now schedules the debounce only for a changed, trimmed query. The existing request cancellation and API are unchanged.

A Playwright regression held the first explorer list response, switched sort to load another first page, then released the held response after page two rendered. Advancing the browser clock past the pending debounce made the page-two assertion fail on the original bundle. The same assertion passed on the rebuilt bundle. During verification the test server initially refused to start because its test clock middleware was registered after the seed client had started the app. Moving registration before startup corrected the fixture.

Run start times use `datetime.now(UTC).isoformat()` and can represent microseconds. Wall-clock readings can repeat in normal use. Equal timestamps are ordered by run ID, which does not encode insertion sequence. A frozen-clock API test traversed all 63 tied runs twice in each direction and verified every page against independently sorted IDs, including the three-run final page. The 200-run browser fixture now assigns consecutive fixed UTC seconds and checks each returned timestamp before navigating.

Verification passed on Windows: the deterministic regression passed, the 200-run test passed all 30 repetitions, and the full browser suite passed all 27 tests. The production build and Prettier check passed. The Python suite passed 49 tests with one Starlette deprecation warning, and both Ruff checks passed.

## 2026-11-22 · Wine measurement harness

The full default run used clean commit `dc51e71` on Windows 11 with Python 3.12.10, an AMD Ryzen AI 7 350 and 23,398,305,792 bytes of RAM. The power record showed AC connected and the Balanced plan. Treat this as a measurement of that configuration. See [the measurement guide](measurements.md) for the high-performance power setup and publication procedure.

Across ten measured Wine pairs and one discarded warm-up per condition, mean end-to-end time was 308.883 ms tracked and 42.161 ms untracked. The mean paired difference was 266.722 ms with a sample standard deviation of 37.103 ms. Mean fit time was 8.090 ms tracked and 8.196 ms untracked. With ten versions the benchmark stored one 12,442-byte blob for 124,420 logical bytes, plus a 98,304-byte SQLite file. The first integrity scan took 6.526 ms for ten 16 KiB blobs and 86.091 ms for ten 10 MiB blobs. Each case also measured four later scans. The first scan followed ingestion and may have benefited from the OS cache. These are descriptive measurements of one workload on one machine.

Verification passed with 50 pytest tests and one Starlette deprecation warning. Ruff lint and formatting passed. The default benchmark exited 0 and wrote both reports under the ignored `work/measurements/20261122T170454552416Z` directory. The N=2 smoke test uses tiny inputs and an in-process API transport.

## 2026-11-22 · HTTP overhead breakdown and RandomForest

The harness now records client-side request timings and uploaded body bytes by class and model run. It reports median and range first in the detail tables, flags trials above three times a positive group median, and reports paired differences by execution order. The port-free smoke test verifies the new fields.

The full run used `--fsync-check` on AC power with the Balanced plan. It measured the current working changes on top of `0296768`. The temporary volume was C: on NTFS. Defender reported no matching path exclusion and OneDrive detection found no known sync root. Raw JSON and Markdown are under the ignored `work/measurements/20261122T172251044632Z` directory.

Wine used 10 pairs. Median paired end-to-end overhead was 276.778 ms, with a 214.965–314.776 ms range. It was 283.268 ms when tracking ran first and 274.918 ms when tracking ran second. Each tracked invocation sent 18 requests and 34,254 uploaded body bytes. The RandomForest used five pairs and had median fit times of 2,287.876 ms tracked and 2,260.018 ms untracked. Its median paired overhead was 291.635 ms, with a 220.197–326.642 ms range. It was 273.420 ms when tracking ran first and 291.635 ms when tracking ran second. Each tracked invocation sent seven requests and 8,979,204 uploaded body bytes. Forest run creation in pair 1, position 2, took 52.924 ms against a 15.972 ms median and was flagged.

Absolute overhead was similar in these two workloads despite the longer forest fit. The measurements also changed upload sizes and request counts, so they cannot isolate the effect of training duration. Pytest passed 50 tests with one Starlette deprecation warning. Ruff lint and format checks passed, and the full harness exited 0.


## 2026-11-23 · Theme contrast and non-color cues

On theme-audit, the baseline recorded three light-mode contrast failures and 104 axe review occurrences. Independent measurements found 96 passing review occurrences and eight failures, including six comparison badges and two repeated table labels. Token extraction produced 18 byte-identical before-and-after screenshots of the same seeded data. The [baseline](theme-contrast-baseline.md) and [follow-up](theme-contrast-review.md) record the findings, color values and ratios.

The final browser matrix passed at 360×800 and 1366×768 in both themes. Its lowest measured focus ratios were 5.01:1 in light and 5.42:1 in dark, with form-control boundaries at 3.84:1 and 4.05:1 respectively. The dark-mode PNG test verified an opaque chart background on white, and history uses dash patterns, markers and a labeled values table. The heading retains its gradient with a single solid-ink switch.

Verification on Windows passed 50 pytest tests, both Ruff checks, all 33 browser tests, the production build and Prettier. npm audit reported zero vulnerabilities. A wheel built from the source archive matched all 11 static asset paths and SHA-256 hashes. The 51.2-second browser run was 18.8 seconds longer than the 32.4-second pre-audit run. Production CSS grew by 9,144 bytes and JavaScript by 173 bytes over the theme baseline, with the latter covering runtime chart tokens, chart cues and the failed icon class. Fonts, logo and notices retained their original bytes.


## 2026-11-23 · Theme design review

The dashboard uses solid ink headings, neutral overview tiles, and restrained neutral control and chart styling. Violet identifies primary actions, active navigation, links, and focus. Status labels and banners carry the semantic colors. A shared radius scale, table and card border, faint surface lift, and neutral row hover keep surfaces consistent. Counts, scores, and dates use tabular numerals in the explorer.

Previous tile icon contrast in Tracked runs, Experiments, Dataset versions, and Artifacts order was 4.72:1, 3.96:1, 4.18:1, and 3.44:1 in light mode, and 5.62:1, 7.27:1, 8.11:1, and 7.95:1 in dark. All four now measure 5.62:1 in light mode and 6.54:1 in dark using the requested values. The former metallic-heading test now verifies solid ink and the absence of a heading gradient in both themes.

Verification passed 50 pytest tests with one Starlette deprecation warning, both Ruff checks, all 33 browser tests, the production build, and Prettier. npm audit reported zero vulnerabilities. The source-archive wheel matched all 11 production static files by path and SHA-256. There are 26 review PNGs at 1366×768 under the ignored work/theme-audit/review directory. The theme-audit branch is ready for screenshot review.


## 2026-11-23 · Dashboard polish

Dataset quality messages and Q&A now agree with singular and plural counts, backed by explicit one- and two-item tests. The sidebar mark is CSS. The neutral-palette pass changed its gradient and bars to gray, so this follow-up restored the violet palette. The separate packaged lab-mark.png still matches the prior SHA-256 aa9db7335178fec43d05d4f3f12601c199f258df5257a42ebd85a23c85ffcb82.

The light Run health dots measure 4.80:1 completed, 4.44:1 running, and 4.81:1 failed against white. Light stat icons measure 6.67:1 on the card white, up from 5.62:1. Dark dots and tile colors retain the previous values. Import CSV is primary on the Run explorer and Dataset library. The disabled Compare treatment is flatter in both themes. Column profile body cells share one font size.

The refreshed contrast audit checks Run health dots and stat icons. A browser test verifies import priority, tile surfaces, disabled Compare differentiation, and uniform profile typography. Existing heading expectations are unchanged. All 50 Python tests, both Ruff checks, all 35 browser tests, the production build, and Prettier passed. npm audit returned zero vulnerabilities. All 11 wheel assets match production by path and SHA-256. Eight updated screenshots are under the ignored work/theme-audit/review directory.


## 2026-11-23 · Release candidate 0.2.0rc4

RC4 packages the changes already on main since v0.2.0rc3. They include early occupied-port reporting and quiet Ctrl+C shutdown, LF checkout normalization, stable explorer pagination with deterministic test seeds, the Wine and RandomForest measurement harness, and the dashboard theme and accessibility work. The dashboard changes include neutral themes, solid ink headings, keyboard focus and contrast checks, non-color chart cues, and the final dataset-quality copy and sidebar polish.

A clean Windows checkout passed 50 Python tests with one Starlette deprecation warning, both Ruff checks, 35 browser tests, the production build and Prettier. npm audit found zero vulnerabilities. The release wheel's 11 static assets matched the production build by path and SHA-256.

The same-machine tester rehearsal used a new Python 3.12.10 virtual environment and a no-cache install of the wheel with the ML extra. Pip check reported no broken requirements. The Wine example ran from the unpacked source archive. The dashboard's Rerun locally action reproduced validation accuracy and macro-F1 with absolute errors of 0 and 0. A second server on the same port exited 1 with the documented single-line message. A real Windows Ctrl+C event produced a normal shutdown and exit 0. The wheel, source archive and verification output are under the ignored work/rc4 directory. Independent installation on a second machine and the student pilot remain separate evidence.


## 2026-12-02 · README screenshot set

Captured five 1366×768 Playwright screenshots from a fresh workspace under work/demo-shots. The classification example generated and imported Wine and trained the logistic regression and decision tree. The learning-curve example trained the Iris classifier. The captures show both explorer themes, the compatible Wine comparison, the logistic run lineage, and the recorded Iris training curve. Rendered content and images were checked for visible paths and usernames.

The image-only commit is `00a3f62`. Image sizes were run-explorer-light.png 117,563 bytes, run-explorer-dark.png 122,753 bytes, compare.png 102,586 bytes, lineage.png 97,814 bytes, charts.png 88,142 bytes. Pytest passed 50 tests with one Starlette deprecation warning. Ruff lint and format checks passed, and Playwright passed 35 tests. The README was outside this change.


## 2026-12-02 · Chart series color and screenshot

The neutral-palette pass had changed all eight chart tokens to gray. The chart palette now uses distinct hues in both themes, with blue and orange as the first pair. The eight light/dark contrast ratios against the canvas are 4.70/3.31, 4.13/3.76, 4.48/3.47, 4.65/3.35, 5.11/3.04, 4.42/3.52, 4.84/3.21, and 4.85/3.21. Chromium protanopia and deuteranopia emulation kept the first pair distinct and above 3:1 against the transformed canvas. History lines retain dash and point cues. The legend and Visible series swatches use small matching fills.

The chart browser test checks that the swatches match their distinct tokens and are 8 px wide. The axe matrix's targeted extension checks all series against the chart surface. The refreshed light-mode chart screenshot is 1366×1354 and 146,153 bytes. It shows the title, tabs, full chart card and Epoch readout from the original disposable Iris demo workspace.

Pytest passed 50 tests, Ruff lint and format passed, and all 35 browser tests passed. The dashboard build and Prettier passed, npm audit returned zero vulnerabilities, and all 11 packaged static files matched the production build by path and SHA-256. Verification output is under work/demo-shots.

## 2026-12-02 — Dashboard recovery and keyboard navigation

The explorer consolidates matching run-list and model-health failures and offers a read-only retry. Connection failures identify the local server and give a recovery step. Catalog and profile retries keep the current view. The command palette and mobile navigation now wrap keyboard focus in both directions. An overflowing column profile has a named, focusable scrolling region and a visible keyboard hint.

Four new Playwright regressions failed against the previous bundle and passed against the rebuilt dashboard. The full Chromium suite passed 40 tests in 58.1 seconds, including the existing chart theme-switch test. The column-profile check covered widths of 390, 768, 1024, 1366 and 1920 pixels. Python passed 50 tests with one existing Starlette deprecation warning. Ruff lint and format, Prettier and the TypeScript production build passed. An independent production build matched all 11 packaged files by relative path and SHA-256. Tests used disposable workspaces. Keyboard checks used Chromium automation. An independent screen-reader walkthrough remains useful.

## 2026-12-02 · Rerun recovery and workspace ownership

The dashboard remembers a pending rerun across reloads and recovers its original child after a lost response. Schema 5 binds the operation UUID and child in one transaction. Existing rerun callers can still omit the UUID. Each `mlw serve` process takes an OS-backed lock on the canonical workspace path. Removal of the lock file is unnecessary. The run overview links to manual recovery when training is interrupted, with the saved logs available.

The browser regression reproduced a second child before the fix and verified that recovery reopens the original child afterward. Python checks cover duplicate binding rollback, replay across app restart, and real Windows server ownership and reacquisition after termination. The unfinished-run browser test opens the recovery guide, reads the saved log, and verifies that viewing it leaves the status intact.

Pytest passed 52 tests with the existing Starlette warning. Playwright passed 37 tests. Ruff lint and format, Prettier, TypeScript and the production build passed. npm audit found zero vulnerabilities. The wheel contained migration 005 and all 11 dashboard files matched by path and SHA-256. Seven CLI tests also passed in a fresh environment installed from that wheel. These were same-machine tests against disposable workspaces. The next release candidate and independent installation remain separate.

## 2026-12-03 · Integrated release-candidate base

`integrate/rc5` starts at `a591194`. Merge `c8300a0` brought in rerun recovery and workspace ownership. Merge `e1ef537` added keyboard navigation, retryable dashboard reads and per-render chart colours. Commit `29709ae` rebuilt the packaged dashboard from the merged sources. The package version for this rehearsal is still 0.2.0rc4.

The first merge was clean. In the second merge both branches appended to this checkpoint file. Both entries were retained in full. The dashboard guide merged automatically with both sections present. Under `src/ml_workspace/static`, Git reported competing names for the Distribution, Figure, HistoryChart and ScoreBars chunks, a rename/delete conflict on the JavaScript entry chunk, and conflicting content in index.html. The merge took the entire reliability bundle, then the separate build commit replaced it. No frontend source or browser test path was edited on both input branches.

The combined browser regression searches a running record by its full ID, wraps keyboard focus in both directions, opens the record, retries an HTTP 503 with the keyboard, follows its manual recovery link and reads its durable log. The run still has its original running status.

The Windows upgrade rehearsal installed the archived rc4 wheel, imported Wine through the classification example from its source archive, trained both models, and reran logistic regression. With that server stopped, the integrated code opened a copy. Schema 4 became 5. Every row in all nine original tables matched, including three runs, one dataset version, thirteen artifacts and the child-to-parent link. All ten stored blob paths and SHA-256 hashes matched. Integrity reported ten verified files and zero findings. Two POSTs with the same operation UUID returned identical HTTP 201 reports, added one child and gave absolute errors of 0.0 for validation accuracy and macro-F1. The rc4 server refused a separate schema-5 copy with exit code 1 and preserved its records and bytes.

A second server using a different OS-assigned port was refused with exit code 1. After forced termination the next process acquired the workspace and read back the child. Concurrent `init` on the already-current schema returned 0 and preserved the schema, records and stored bytes. It opens the directory directly outside the server lock. CLI read, create and finish operations succeeded through the owning API. The one-way migration and backup procedure are in the operations guide. The README records the existing whole-CSV profiling cost.

All seven verification commands exited 0. Pytest passed 52 tests in 48.99 s with the existing Starlette warning. Ruff lint passed and Ruff format checked 51 files. Playwright passed 42 Chromium tests in 1.2 min. The TypeScript and Vite build and Prettier passed. npm audit reported zero vulnerabilities. A separately generated production build matched all 11 wheel assets by path and SHA-256, and the wheel contained migration 005. The local transcript and hash list are in the integration worktree under `work/verification.txt`. Independent-machine release validation is pending.

## 2026-12-03 · Release candidate 0.2.0rc5

Since rc4, the dashboard gained the screenshot tour, distinct chart series and theme-aware chart axes, retryable reads, keyboard focus containment in search and mobile navigation, and a keyboard scrolling hint for wide column profiles. Rerun operation IDs recover the original child after a lost response. Schema 5 records those bindings. The server enforces one owner per workspace, and interrupted runs link to recovery instructions and saved logs. The operations guide documents the one-way upgrade and backup procedure.

The local release gate covers the full Python and Chromium suites, Ruff, Prettier, the production build, npm audit, wheel asset and migration hashes, a fresh Windows installation, and an upgrade from the archived rc4 wheel on a disposable copy. The command transcript and release artifacts are under `work/rc5/`. An independent-machine installation and student evaluation remain pending.

## 2026-12-04 · Run identity and recorded evidence

Schema 5 now supplies searchable automatic labels, direct parent links, verification freshness and a paginated metric catalog. The explorer supports workspace-scoped metric columns and local timestamps with full UTC precision. Unknown units stay raw. Independent attempts and reruns are labeled separately from execution status. The cache and preference scope are documented in the API guide.

On disposable workspaces, 56 Python and 47 Playwright tests passed, including both themes and viewport sizes. Python emitted one existing TestClient deprecation warning. Ruff lint and format, Prettier, TypeScript/Vite and npm audit passed (zero reported vulnerabilities). A clean-source wheel matched all 11 production assets by path and SHA-256. The archived rc5 SDK read all three runs in a copy of the tester workspace. SQL records and blob digests matched before and after inspection.

Two interim browser regressions involved the Iris source contract and lowercase ID search accessibility. Both original tests now pass. A contrast check initially sampled transitional colors. The final test starts with the selected theme and waits for the populated table. An initial wheel built in a reused setuptools build directory contained stale chunks. Fresh-source packaging produced the verified wheel.

On the same machine and Python environment, 220 disposable runs, a 10-row page at offset 100, five warm-ups and 100 measured TestClient requests gave median/p95 latency of 4.92/6.69 ms on rc5 and 5.31/9.97 ms after this change. Both executed four SELECT statements per nonempty page. This sample describes local list latency only. Review screenshots and verification outputs are under the ignored work folder. Formal README publication and release preparation are deferred.

### Run identity review and regression coverage

Exact timestamps now appear on keyboard focus as well as hover. Enter or tap keeps the exact value open. Rerun details explain when score differences exceed or fall within the saved tolerance. The new browser assertions reproduced both omissions against the previous bundle. Interim browser runs exposed two fixture issues. The new test could choose a rerun as its parent, and a child inserted into the Iris experiment displaced the learning-curve record used by later tests. The new test now creates its own original and child in a dedicated experiment.

The 200-run browser test also checks that changing metric columns preserves the page and selected run, and that both Explorer and workspace search find generated labels. The Python tests exercise two actual workspace scopes and a 200-run metadata query budget. A list page uses four SQL reads and a metric catalog page uses two, with no blob lookups. The archived rc5 client read the three runs in the disposable copy, whose database records and stored blob hashes matched before and after.

Final checks passed with 58 Python tests and 48 Chromium tests, including the light and dark contrast matrix and the UTC, Asia/Kolkata and repeated-hour New York cases. Ruff lint and format, TypeScript/Vite, Prettier and npm audit passed. All 11 wheel assets matched the production build by path and SHA-256. Logs are in work/identity-followup-*.txt.

### Run identity handoff

The implementation is split across automatic labels (`a813c49`), verification cache (`c18f32e`), metric catalog and preference scope (`f8a03af`), run identity and timestamp presentation (`067fea2`), explorer preferences and browser coverage (`8fc0194`), and packaging and contracts (`a2fe487`). The follow-up at `9bb926e` completes the keyboard timestamp and rerun explanation checks.

The larger list benchmark used a disposable 220-run workspace per batch, a 10-row page at offset 100, the same local Python environment, and an rc5/current/current/rc5 order. Each batch discarded 20 warm-ups and timed 400 requests through FastAPI TestClient, including application and SQLite work. The p95 is the nearest-rank percentile.

| Revision | Measured requests | Median | P95 | P95 by batch |
| --- | ---: | ---: | ---: | --- |
| Tagged rc5 (`e4a0520`) | 800 | 7.12 ms | 11.17 ms | 11.24 ms, 10.94 ms |
| Run identity (`9bb926e`) | 800 | 4.54 ms | 6.76 ms | 6.95 ms, 6.42 ms |

Each measured request issued four SELECT statements. The earlier 100-request p95 increase did not recur. The measurements include host scheduling, connection setup and storage variability. They do not isolate the cause of the original tail latency or establish a speedup for larger datasets or other machines. Raw ordered samples and the benchmark script are in `work/identity-bench-400*`.

A real Wine rerun showed **Not checked** and **Verification pending this session** after a server restart. Opening the child restored **Reproduced**. The Python query-budget test blocks artifact reads and blob path lookups while exercising list and catalog requests. The 200-run browser test checks that the explorer issues exactly one latest-run detail request and one small-snapshot profile request, including after pagination, filtering and workspace search.

README images were captured from freshly trained Wine and Iris examples and a real Wine rerun in a disposable workspace. The Help center and dashboard guide explain the controls, and the development plan records the remaining evaluation estimate and deferred features. The README quick start identifies the tagged rc5 wheel separately from the current dashboard screenshots.

Final handoff verification passed with 58 Python tests and 48 Chromium tests. Ruff lint and format, Prettier, TypeScript/Vite, npm audit with zero reported vulnerabilities, and all 11 wheel asset paths and SHA-256 hashes passed. The complete output is in work/identity-fgh-*.txt and work/identity-publication-proof.txt. Independent-machine evaluation remains pending.

## 2026-12-04 · Release candidate 0.2.0rc6

Since rc5, the dashboard adds searchable run labels, direct parent links, copyable full IDs, exact local and UTC timestamps, and separate execution and reproduction states. Verification outcomes are scoped to the running server and expose the check time, tolerance and reason when evidence is unavailable. The explorer supports up to three workspace-scoped metric columns and preserves raw scores when their units are unrecorded. Recorded evidence wording, the Help center, README screenshots and the MIT license are included.

The release gate covers the full Python and Chromium suites, lint, formatting, the production build, npm audit, wheel asset and migration hashes, and a fresh install from the wheel and source archive. The compatibility rehearsal opens a disposable copy of an rc5 Wine workspace with rc6, then opens it again with the archived rc5 wheel. The schema remains 5. Release artifacts, exact output and same-machine verification results are kept under `work/rc6/`. An independent installation and student evaluation remain separate checkpoints.

## 2026-12-06 · Stage 7.1 validation prediction evidence

The development branch adds a [versioned prediction artifact](decisions/005-validation-predictions.md) to newly produced originals and supported reruns. Its validator checks dataset and artifact identities, observed labels, ordered validation membership, probability vectors, and both recorded scores. The two Wine models keep 106 training rows, 36 scored validation rows and 36 reserved held-out rows. Logistic regression scored 100% accuracy and 1.000 macro-F1. The tree scored 91.67% accuracy and 0.923 macro-F1.

The initial integration assertion failed on the missing artifact before implementation. The full Python suite passed 78 tests with the existing Starlette test-client deprecation warning. Tests covered malformed records, score mismatches, held-out index rejection, and failed evidence uploads in both original and child runs. Ruff lint and format passed. All 48 Chromium tests passed with the development package installed in an isolated environment. The initial browser run resolved the isolated worker to rc6 and failed the three rerun cases.

An automated check copied the archived rc6 tester workspace, reran a historical child with zero absolute score errors, and rejected the altered source digest. Every old run record and referenced artifact digest was preserved. The installed rc6 application reopened the schema-5 copy and read the legacy runs. Its source allowlist does not recognize the new development source bytes.

Stage 6 still needs independent installation and the participant pilot. Stage 7.2 awaits approval.

## Stage 7.2 · Prediction Explorer

**2026-12-06 · Local development checkpoint, awaiting owner review.** Starting worktree was clean at `0dd2b3a`. Main and the peeled rc6 tag both resolved to `e2efaf9bbd23c7a683b477784b4d9ceada81c1b0`. Stage 6 independent installation and participant evaluation remain open.

### Delivered

Run detail exposes validation predictions, matrix-cell and correctness filters, paginated rows, per-class metrics, observed and predicted labels, recorded probabilities, snapshot features and a copyable citation. Filtering preserves the full matrix and per-class denominators. Historical runs without predictions and unfinished runs have explicit unavailable states. See the [HTTP contract](api.md#recorded-validation-predictions-unreleased-stage-72), [dashboard guide](dashboard.md#inspect-validation-predictions-unreleased-stage-72), [light desktop](images/prediction-explorer-light.png) and [dark mobile](images/prediction-explorer-dark.png).

### Preflight and initial failures

Development used Python 3.12.10 from `.stage7-venv/Scripts/python.exe`, importing this checkout's `src/ml_workspace`. The editable distribution shares rc6's version string. The normalized rerun recipe SHA-256 was `6cdb60c74f37a8c8b8d1c04b735c55f99a5d74ee59e6861edb6939f51fb5ebf2`. The earlier browser fixture could import development code through the environment while its isolated worker imported an installed archive. The fixture now starts with `-I` and checks its package version, import paths and worker source before creating a workspace. Selecting the archived tester interpreter explicitly produced “Browser worker identity mismatch” and exited before training.

Eight new backend cases failed against the baseline (missing routes and class-statistics module). The first browser case failed on the missing historical-evidence state. Initial Ruff found three overlong lines and an import-order error. A stronger keyboard assertion then caught focus loss after matrix filtering. Keeping controls mounted while clearing the previous rows fixed it. The first complete browser suite passed 49/50. Its rerun recovery case observed three children while expecting four during a fresh worker startup. The test now waits for the actual 201 response, checks for a distinct child ID and asserts the exact count. The final suites ran without retries.

### Safety audit and compatibility

- Both new routes are GET-only. Every requested page or row validates prediction, manifest, split and snapshot bytes, ordered validation membership, label and probability contracts, run and dataset identity, and both aggregate metrics. Storage size and hash are checked on the same bytes parsed. No estimator is loaded. Cross-origin writes returned 403.
- Missing or damaged registered bytes returned 500. Malformed JSON, oversize records, wrong bindings, missing rows and changed recorded metrics returned 422. The validator regression suite also rejected duplicate and substituted held-out indices, wrong labels and invalid probabilities. Training, held-out and nonexistent row requests returned the same 404. No history was backfilled.
- All corruption exercises used disposable workspaces. On a copy of the archived rc6 tester workspace, historical originals and children showed unavailable evidence. A historical child used as parent produced a new 36-row artifact with zero absolute score errors. The archived records and every referenced digest were preserved. Altered source was rejected. The installed rc6 wheel reopened the copy, and SQLite reported schema 5.
- Run Explorer's 200-run checks passed. Listing 1 or 100 records took four SELECTs with artifact and blob reads forbidden. Browser list navigation, search and filtering issued just the existing detail and profile reads.

### Final verification

| Check | Observed result |
| --- | --- |
| Complete Python regression suite, archived paths supplied | 90 passed in 91.64 s, one existing Starlette TestClient deprecation warning |
| Complete Chromium Playwright suite | 50 passed in 1.6 min |
| Prediction accessibility and recovery | Zero axe WCAG A/AA findings in the tested 1366 px light and 360 px dark views. Verified keyboard activation and retained matrix focus, accessible labels, no page overflow, error, loading, retry and reload. |
| Ruff | Lint passed. All 30 checked files formatted. |
| Frontend | Prettier passed. TypeScript and Vite production build passed. |
| Dependency checks | npm audit reported 0 vulnerabilities. pip-audit reported no known vulnerabilities in auditable installed dependencies and skipped the private project. uv verified 33 installed packages and the lockfile. |
| Distribution | Built the wheel from the sdist. SHA-256 and paths matched for all 11 static files and five migrations across checkout, wheel and sdist. Verified API module bytes and exercised both endpoints through an isolated install of the built wheel. |

### Performance and limits

On this Windows machine an in-process HTTP TestClient exercised a newly trained Wine decision tree through the installed wheel. Five warm-up rounds preceded 100 interleaved requests per operation. Median and nearest-rank p95 are in milliseconds.

| Operation | Median | p95 |
| --- | ---: | ---: |
| First 10 validation rows with full summary | 5.04 | 7.60 |
| Incorrect rows with full summary | 5.03 | 7.37 |
| Validation row with probabilities and features | 5.17 | 7.49 |

The observed decision-tree matrix was `[[11,1,0],[2,12,0],[0,0,10]]`, totaling 33 correct of 36 validation rows. The other 36 held-out rows stayed outside the explorer. The measurements cover warm local HTTP application calls on this dataset. Each request revalidates the evidence. The limits are 8 MiB per snapshot, 1 MiB per structured artifact, 64 classes and 100 rows per API page. Human screen-reader assessment and multi-machine performance were outside this check.

Local implementation commits: `6904474` (API, integrity and tests), `a98edb5` (browser safeguard and rerun recovery check), `b9761e4` (interface, browser coverage and production bundle). The GitHub freeze remains in effect.

## Stage 7.3 · Model Disagreement Analysis

**Local development checkpoint, awaiting owner review.** Clean starting commit 30facfa. Schema 5 and release instructions are unchanged. Main and v0.2.0rc6 remain at e2efaf9. Stage 6 independent installation and participant evaluation remain open.

The new [pair endpoints](api.md#paired-validation-predictions-unreleased-stage-73) reuse the aggregate comparison verdict. Each run independently validates its prediction contract, manifest, snapshot, split and raw metrics. A request-local cache shares only verified bytes under matching digest, registered size and size limit. Pair reads execute no model and write no evidence. The [comparison interface](dashboard.md#inspect-model-disagreements-unreleased-stage-73) loads rows on demand. References retain each run ID, prediction digest and validation row index.

### Scientific and safety results

With logistic regression on the left and the tree on the right, 33 of 36 validation rows were correct on both sides. The three left-only correct rows were 25 (actual 0, tree 1), 65 and 71 (actual 1, tree 0). All 36 test rows remained held out. Tests cover swapping, pagination, a genuine zero-disagreement rerun, equal aggregate metrics with four different predicted labels, and two different incorrect predictions on the same row. Accuracy delta uses unrounded inputs and absolute tolerance 2e-12 plus two ulps at 1.0. No causal or significance inference is made.

The audit exercised simultaneous opposite-order requests, excluded rows, invalid parameters, unauthorized cross-origin writes, corrupt or missing registered bytes, malformed records, changed bindings, and incompatible partitions. The pair test verified a single read per distinct digest on the measured pair. Existing Run Explorer budget tests retained four SELECTs and zero artifact reads. Browser coverage included delayed filter and row responses, rapid selection and swapping, detail retry, keyboard controls, accessible names, axe scans and mobile overflow checks.

### Verification and resolved failures

- The pre-implementation Wine regression failed with 404. On the final backend the full suite passed **93 tests in 99.21 s**, with one existing TestClient deprecation warning. Tests used disposable workspaces.
- The final production build passed **54 Chromium tests in 1.8 min**. Earlier full runs finished 48/54, 49/54 and 53/54. Corrections addressed accessible test selectors, a keyboard-inaccessible comparison table scroll area and a dark-theme focus outline measuring only 1.22:1. An intermediate run also detected inconsistent test options while the browser specification was being revised. The final run used a fixed configuration. The single-run Predictions interface was untouched.
- Python 3.12.10 loaded the branch editable package. The isolated worker recipe digest was 6cdb60c74f37a8c8b8d1c04b735c55f99a5d74ee59e6861edb6939f51fb5ebf2. The negative preflight rejected the archived worker. A copied rc6 workspace supported aggregate comparisons and reported unavailable row evidence. All three historical runs, ten blob hashes and the logical SQL dump survived the read rehearsal. Storage reported healthy. The archived-child rerun, altered-source rejection and rc6 reopen tests also passed. A temporary audit helper initially held a Windows SQLite handle during cleanup. Explicit closure fixed the rehearsal.
- Ruff lint and format, Prettier, TypeScript/Vite, lock verification and installed-dependency consistency passed. An initial Ruff run identified test formatting and lambda style issues. Offline npm audit reported zero findings. pip-audit could not refresh PyPI metadata with outbound access disabled. An offline scan checked all 32 installed third-party package names and exact versions against the cached PyPI release advisory responses dated 2026-12-06; zero findings. The private project was excluded. Both dependency lockfiles match the accepted baseline. These results describe locally available advisory data.
- The local wheel built from the sdist matched all 11 dashboard files and five migrations by path and SHA-256. API and disagreement module bytes matched the checkout. The isolated wheel install served both new routes and passed the archived storage rehearsal.

### Performance and screenshots

Final installed wheel, one Windows machine, 36 validation rows, in-process HTTP client, five warm-up rounds and 100 interleaved requests per operation:

| Operation | Median | p95 |
| --- | ---: | ---: |
| All labels, first page | 8.88 ms | 11.47 ms |
| Different labels, first page | 8.72 ms | 11.69 ms |
| Paired row detail | 9.16 ms | 10.92 ms |

The 25 ms warm p95 threshold triggers investigation. A separate disposable boundary fixture combined an 8,388,231-byte snapshot, two 1 MiB prediction records and 64 classes. It took 0.248 s with 52,478,224 bytes peak traced Python allocations. This figure excludes native allocations and process overhead. Neither measurement establishes a cross-machine bound.

[Light desktop](images/paired-light-1366.png) · [Dark desktop](images/paired-dark-1366.png) · [Light mobile](images/paired-light-360.png) · [Dark mobile](images/paired-dark-360.png).

Local commits a86a37b (failing scientific specification), 006c117 (pair API and integrity tests), b567968 (comparison UI, accessibility and browser coverage). Further implementation and Stage 7.2 visual maintenance require separate owner approval.

## 2026-12-07 · Stage 7.2–7.3 dashboard maintenance

The maintenance checkpoint started at accepted commit `ee60a00` on `development/stage-7`. The dashboard now groups the matrix headings, marks correct and incorrect cells with symbols, and supports all 4,096 cells with one Tab stop and directional movement. Run identity and evidence references expand on demand. Exact timestamps, raw probabilities, full IDs and citations remain copyable. Compare runs presents global correctness counts, a separate filtered count, a desktop results table, stacked mobile results, and a selected-row inspector with class-aligned probability bars.

### Baseline and fixes

Five new browser tests failed before implementation. At 360 px the matrix headings overflowed their wrapper. At 1366 px the cells lacked a correctness cue. The large matrix lacked a single Tab stop. A separate real-viewport sticky-header probe passed at 360, 768 and 1366 px before and after maintenance. The header rule was left in place. The first capture command selected zero tests because its grep pattern was anchored to the bare test title. Re-running by theme captured the four baseline viewports.

Intermediate checks found 4.28:1 contrast on the selected row, a clipped mobile inspection control, and dark chart controls with a 1.54:1 boundary or no boundary. The fixes use existing text and control-border tokens, shorter column headings, and an inset inspection focus ring. The viewport review also found unequal physical bar widths. Equal-width columns and a geometry assertion now enforce the shared scale. The browser harness now verifies the actual text passed to clipboard writes, locates the native filter by its role, opens the identity details before checking exact timestamps, and waits for the rerun worker to commit and lose its response before asserting recovery. The 503 fixture stays intercepted until the error appears, accounting for the first request being cancelled during a React remount. A zoom probe initially kept Playwright's emulated viewport. With the browser's native viewport, actual 200% Chromium zoom confirmed 391 CSS pixels, legible matrix headings, reverse Tab and comparison reflow.

### Acceptance

- Full Python suite with archived paths supplied passed 93 tests in 159.35 s. Existing TestClient deprecation warning. The full browser suite passed 63 tests in 3.1 min, including both axe matrices and the equal-width probability-bar check. The browser run covered light and dark at 360 and 1366 px, existing targeted contrast checks, keyboard and cancellation behavior, and the 200-run Explorer. Human screen-reader testing remains open.
- The Wine pair retained rows 25, 65 and 71 as the three disagreements, with 33 both correct and 36 held-out rows excluded. The unchanged API and database implementation passed the existing integrity, corruption, cross-origin write, partition and query-budget checks. Tests used disposable workspaces. Explorer retained four SELECTs and zero artifact reads for the paged list. Exact-value disclosures issued no evidence rereads.
- Python 3.12.10 imported the editable checkout. The isolated worker source fingerprint remained `6cdb60c74f37a8c8b8d1c04b735c55f99a5d74ee59e6861edb6939f51fb5ebf2`. The fixture rejected the archived worker. The installed-wheel storage rehearsal preserved all three historical rc6 runs, ten blob hashes and the logical SQL dump. Storage reported healthy on schema 5. The historical-child rerun and archived reopening tests passed.
- Ruff lint and format, Prettier, TypeScript and Vite, lock and installed dependency checks passed. Offline npm audit reported zero findings. All 32 auditable installed Python dependency versions matched the cached December 6 PyPI responses and had zero listed findings. A live advisory refresh was outside the remote freeze. The wheel built from the sdist matched all 11 static files and five migrations by path and SHA-256. Both inspectors opened from the installed wheel in Chromium.

### Measurements

The synthetic 64-class browser fixture measured 527 ms from opening the tab to detecting all cells, 142 ms for Ctrl+End and the focus assertion, and 7,382,232 bytes of additional Chromium JavaScript heap. The render duration includes Playwright, the fixture HTTP exchange and table layout. The memory figure is a Chromium JavaScript heap delta. It excludes native memory and is a single local sample.

The installed-wheel Wine benchmark used five warm-ups and 100 interleaved in-process requests per operation. An initial run alongside browser tests reached 26.56–28.04 ms paired p95. The follow-up ran after the browser suites finished.

| Operation | Median | p95 |
| --- | ---: | ---: |
| Single-run first page | 11.08 ms | 16.51 ms |
| Single-run incorrect rows | 11.62 ms | 16.08 ms |
| Single-run row detail | 10.96 ms | 15.77 ms |
| Paired first page, all labels | 14.98 ms | 19.83 ms |
| Paired first page, different labels | 14.72 ms | 18.52 ms |
| Paired row detail | 15.13 ms | 22.12 ms |

The 25 ms warm p95 threshold is an investigation trigger for the local Wine workload. The measurements are specific to this host and workload.

[Before and after viewport screenshots](images/prediction-maintenance/README.md) cover both themes at mobile and desktop widths. Local commits `42748c0` (baseline regressions), `8b98de2` (single-run inspection and matrix navigation) and `d6d3d29` (paired comparison, controls and bundle), and `1293c33` (equal-width probability bars). Main and `v0.2.0rc6` remain at `e2efaf9`. Stage 6 independent installation and participant evaluation remain open. Stage 7.4 awaits separate approval.

## 2026-12-07 · Stage 7.4a–b numerical inference evidence

Started at accepted commit `6a79ad7` on `development/stage-7`. The decision tree records a versioned numerical export before a supported new original or rerun completes. The reader verifies bounded artifact bytes, source and dataset bindings, topology, training ranges and parity with recorded validation evidence. The held-out rows remain excluded. The registered `model.pkl` digest is a provenance field. The reader never opens the binary. See [the contract and proposed transport bounds](decisions/007-numerical-inference-evidence.md).

### Independent qualification

Tested Python 3.12.10, scikit-learn 1.9.1 and NumPy 2.5.5. The tree matched 36/36 validation classes with maximum probability error 0 on both the original and the child. Threshold probes covered neighboring binary32 values, several distinct binary64 values mapping to the same binary32 and paths that a binary64-only implementation would route differently. Additional checks covered all leaves, the fitted tie rule, signs of zero, binary32 extrema and subnormals, overflow, class ordering and malformed state. These are finite checks for the tested build and recipes.

The logistic candidate matched 36/36 validation classes with maximum probability error 2.22e-16 on both the original and the child. The validation rows alone would have missed the following failures. Both inputs are in the declared finite domain. Exact class agreement and the 1e-12 absolute probability tolerance remain the gates.

| Probe | scikit-learn class | Candidate class | Maximum probability error |
| --- | ---: | ---: | ---: |
| Near a tied class score | 1 | 2 | 1.11e-16 |
| Extreme finite features | 0 | 2 | 0.5 |

Inputs in the feature order documented in the contract:

```text
[12.85, 3.27, 2.58, 22.0, 106.0, 1.65, 0.6, 0.6, 0.96, 5.58, 1.306555990358805, 2.11, 570.0]
[1.305e21, 1.73e20, 2.04e20, 1.24e21, 9.2e21, 2.7200000000000003e20, 3.27e20, 1.7000000000000002e19, 2.91e20, 7.2e20, -5.391050663354805e20, 2.91e20, 1.15e23]
```

The candidate uses the fitted scaler, sums binary64 coefficient products in feature order, adds the intercept, takes the first maximum and computes maximum-shifted softmax. The extreme input produced probabilities [0.5, 0, 0.5] in scikit-learn and [0, 0, 1] with the candidate. The candidate stays unqualified. New logistic originals and children still record their usual evidence and completed reruns reproduced both reported scores with zero error.

### Tests, audit and compatibility

- The first eight new tests failed on the accepted base. The numerical loader and historical digest constant were absent, no export was saved and the required-upload failure could not be triggered. After implementation, these tests and the additional tied-leaf and rehashed-content checks passed. Ruff initially found test import placement and ordering issues. The imports were corrected and Ruff lint and format passed.
- The full Python suite passed 103 tests in 60.05 seconds and again in 57.84 seconds on the final implementation, with one existing Starlette TestClient deprecation warning. The complete Playwright suite passed 63 tests in 1.4 minutes, including the existing light and dark desktop/mobile accessibility matrix. The four-SELECT Explorer regression, paired Wine disagreement count, and existing origin and localhost safeguards passed. No new playground browser or transport tests apply before routes and UI are implemented.
- Malformed and oversized evidence, topology, source and run linkage, ranges, rehashed but incorrect numerical state, and failure lifecycle passed on disposable workspaces. The loader test rejected any open of the registered model binary. Old source allowlists were retained and the accepted Stage 7 normalized worker digest `6cdb60c74f37a8c8b8d1c04b735c55f99a5d74ee59e6861edb6939f51fb5ebf2` is now explicit. The development worker was `646e93d0ceb40232e7f2e6bd6bc16cbbc5b3f61805b58b0a263f59639bd2081d`. The browser preflight rejected the archived worker before workspace startup.
- Archived rc6 and pre-7.4 Stage 7 originals and children remained eligible for supported reruns. Read-only rehearsal on disposable copies preserved the logical SQL dump, schema 5 and all blob hashes for three rc6 runs (10 blobs), four pre-7.4 runs (15 blobs), and four 7.4 runs (17 blobs). Storage was healthy for all three copies. Historical data had no numerical exports. The new tree original and rerun both had independently verified exports.
- Prettier, TypeScript/Vite and the offline uv lock check passed. The development environment had no pip module or standalone msgpack. The dependency checks were rerun with uv and the cache reader with the existing Python pip-vendored decoder. The installed development, base-wheel and ML-wheel dependency checks passed. Offline npm audit reported zero findings. The 32 exact installed third-party Python versions had zero findings in cached December 6 PyPI responses. Live advisory refresh was unavailable under the freeze.
- The wheel built from the sdist matched all 11 static files and 5 migrations by path and SHA-256. The packaged numerical modules matched the checkout. In an isolated ML wheel install, the sdist example and supported reruns produced the expected completed runs. The base wheel read and evaluated both tree exports with scikit-learn absent. The workspace remained healthy.

### Measurements

Wheel A was the accepted checkout build, B the numerical export build. Fresh-process A–B–B–A alternation used the same interpreter, dependencies and copied pre-7.4 Wine workspace. Each pair summary transport used five warm-up requests and 100 timed requests. Cold is the first request after starting its transport and may still benefit from the OS cache.

| Build | In-process cold / median / p95, ms | Loopback cold / median / p95, ms |
| --- | --- | --- |
| A | 34.65 / 4.68 / 5.88 | 12.51 / 4.21 / 4.87 |
| B | 27.07 / 4.59 / 5.65 | 12.63 / 4.01 / 4.60 |
| B | 62.90 / 4.60 / 5.56 | 11.43 / 4.15 / 4.86 |
| A | 22.46 / 4.56 / 5.41 | 10.12 / 4.33 / 5.59 |

The earlier latency increase remains open. The quiet A–B comparison did not reproduce it and cannot establish its cause. The 25 ms warm p95 investigation trigger remains in use.

Base-wheel internal verification of the 3,152-byte export measured 1.49 ms median and 1.60 ms p95. Parsing a valid export padded to 64 KiB measured 0.44 ms median and 0.49 ms p95. Numerical evaluation averaged 2.56 microseconds over 20,000 calls. Two threads ran 40 verified reads and cap-size parses each. Traced Python allocations peaked at 528,810 bytes. Process working set moved from 60,284,928 to 60,895,232 bytes, with a lifetime peak of 64,577,536 bytes. These are internal measurements on this host. Route-level admission, network latency and overload behavior await implementation.

Local commits `f6038a8` (failing export and historical regressions) and `85cd09d` (qualified tree artifact and verification). Main and `v0.2.0rc6` are frozen at `e2efaf9`. Stage 6 independent installation and participant evaluation remain open. Stage 7.4c requires owner approval.

## 2026-12-07 · Stage 7.4c Model Playground

Development started at `555a3ba`. The run detail Playground can compute a local prediction from a recorded numerical tree. It loads editable validation samples, shows the fitted training ranges and keeps the saved validation result and new computation in separate panels. A copied receipt carries the exact submitted binary64 feature identities, input digest, evaluator revision, model digest and class-labelled output. Edits and navigation invalidate older submissions.

The shared service owns transport, admission, model identity checks and receipt construction. One statically registered adapter supplies the qualified Wine tree. An adapter interface fixture with two features and string class labels, plus a browser fixture with changing capabilities, verify the interface independently of Wine qualification. Logistic inference remains withheld. Historical Wine runs remain available for inspection, comparison and supported reruns. See the [adapter design](architecture.md#local-inference-adapters), [API contract](api.md#model-playground-unreleased-stage-74c), and [viewport captures](images/model-playground/README.md).

### Red tests and fixes

Seven initial backend tests failed on the accepted baseline. The routes returned 404, no numerical receipt metadata was available, the blocked workers never started, and the raw streaming test received 404 instead of 413. The synthetic browser test failed because the Playground exposed no feature controls. Ruff flagged imports in the new fixture and long test lines. The tests were formatted and the fixture registered as a pytest plugin. An initial Prettier invocation used a path relative to the wrong directory. Re-running with the explicit frontend file path succeeded.

The installed-wheel smoke initially searched for assets under `/assets/` and missed the dashboard's `/dashboard-assets/` mount. With the correct mount the smoke verified the asset responses and computed both the original and rerun tree predictions via the API from the base environment. The existing Starlette TestClient deprecation and Node test runner warnings persisted.

### Safety and verification

- Endpoint parity checks cover the original and child, all 36 saved validation rows, reachable threshold neighbors and the fitted tie rule in an isolated test fixture. Classes agree exactly and probabilities meet the absolute tolerance of `1e-12`. The request parser preserves signed zero and signed underflow zero. Different binary64 inputs with the same binary32 traversal can have different receipt digests. Held-out indices return 404 from the recorded validation-row route.
- Streaming rejection was checked at 8,191, 8,192 and 8,193 bytes and through an ASGI probe that fails if more data is read after the cap is crossed. Real loopback tests cover mixed GET/POST admission, overload before additional work, an interrupted upload, an actual five-second upload deadline, an interrupted response with active work, a worker exception and subsequent recovery. Foreign and null origins, non-loopback hosts, malformed inputs, stale identities and damaged export bytes were refused.
- Archived rc6 and Stage 7 datasets were tested in disposable copies. Playground requests preserved schema 5, logical SQL contents and every existing blob hash. Historical tree absence, withheld logistic inference, incomplete runs and damaged evidence are distinct. Existing supported reruns, the four-SELECT Explorer budget and recorded scientific contracts passed the regression suite.
- The release candidate's worker was rejected by the browser preflight. The isolated development interpreter was CPython 3.12.10, importing this checkout with normalized worker digest `646e93d0ceb40232e7f2e6bd6bc16cbbc5b3f61805b58b0a263f59639bd2081d`. Ruff, Prettier, TypeScript/Vite, the offline uv lock check and development/base/ML installed dependency checks passed.
- The sdist and locally built wheel matched the 11 static files and five migrations by path and SHA-256. The ML-extra wheel produced and reran both reference families from the sdist example. The installed base wheel served the dashboard and verified and predicted the original and child tree without scikit-learn. The Chromium browser smoke passed at actual 200% zoom and 391 effective CSS pixels, including keyboard submission and invalid-field focus.
- Offline npm audit reported zero advisories. The 32 exact installed third-party Python versions had zero listed findings in the December 6 cached PyPI responses. Live advisory refresh was unavailable under the freeze. Human screen-reader testing and cross-machine evaluation remain open. Automated checks distinguish the two probability tables and include axe in both themes at mobile and desktop sizes.

### Suite results

| Outcome | Result |
| --- | --- |
| Passed | Python passed 116 tests in 121.42 s, then 116 again in 150.48 s after synchronizing the loopback fixture. Both runs enabled the historical workspace fixtures. Final Chromium suite 69 tests in 2.1 min. |
| Failed before implementation | Seven backend regressions and one synthetic browser regression. The later wheel harness's asset-mount assertion also failed initially and passed after correcting the URL. |
| Skipped | Zero automated tests in the final suites. |
| Unavailable | A live advisory refresh during the network freeze and a human screen-reader session. Stage 6 independent installation and participant evaluation remain open. |

### Controlled measurements

The second A–B–B–A run used fresh processes, matching dependencies and copies of the same pre-7.4 Wine workspace. A was the accepted 7.4a–b wheel. B was the 7.4c wheel. Each transport had five warm-ups and 100 timed paired prediction requests. Cold includes the first request on the transport and may benefit from operating-system caches.

| Build | In-process cold / median / p95, ms | Loopback cold / median / p95, ms |
| --- | --- | --- |
| A | 69.74 / 8.68 / 11.12 | 19.68 / 6.68 / 9.21 |
| B | 97.06 / 9.49 / 18.58 | 17.61 / 7.93 / 10.65 |
| B | 51.31 / 9.24 / 12.20 | 14.82 / 7.42 / 8.94 |
| A | 42.53 / 8.12 / 14.06 | 16.89 / 6.77 / 10.07 |

One candidate batch in the first run hit 26.35 ms in-process p95. The repeat did not cross the 25 ms investigation threshold. The variation remains an open investigation. These runs do not establish a cause.

| Playground operation on the installed base wheel | In-process cold / median / p95, ms | Loopback cold / median / p95, ms |
| --- | --- | --- |
| Metadata | 6.85 / 7.18 / 9.92 | 7.65 / 8.14 / 9.80 |
| Prediction | 10.44 / 7.72 / 10.43 | 7.75 / 7.25 / 9.62 |
| Rejection with two active uploads | — | 2.23 / 1.25 / 1.77 |

The overload measurement initially timed out waiting for both sockets to enter the upload reader. The successful repeat synchronized on each server's HTTP 100 Continue reply. The loopback regression uses the same signal. The first accepted metadata reply after disconnect took 7.61 ms. Two clients completed 40 requests each at the 8,192-byte cap. Traced Python allocations peaked at 786,023 bytes. Working set grew from 66,449,408 to 69,410,816 bytes, with a process lifetime peak of 69,554,176 bytes. Results are local measurements, including application and transport overhead.

Local implementation commits `88a4639`, `696d5fc`, `989e4a3`, `bd6d098` and `fd036f5` preserve the GitHub freeze. Main and `v0.2.0rc6` remain at `e2efaf9`. Further stages require explicit approval.


## 2026-12-07 · Stage 7.4d consolidated Playground qualification

Started at `021de16` on `development/stage-7`. The [training profile](decisions/007-numerical-inference-evidence.md#consolidated-qualification) now checks all recorded estimator settings, Python, Windows build and five ML package versions after evidence integrity and numerical reconciliation. A coherent out-of-profile tree uses `recipe_unsupported`. Contradictory evidence retains the integrity error. Local Playground refusals use `403`, `local_request_required` and `Cache-Control: no-store`. Regression tests preserve the existing refusal envelope on other write endpoints.

The dashboard keeps the last loaded sample and its editable values while a replacement is pending. Failure gives a retry for the requested row. Editing cancels pending replacement. The result renders only when the active request and model identities agree and every ordered receipt input matches the submitted binary64 identity. An unsupported output kind has a readable unavailable state. Wine decision tree remains the sole registration. Logistic remains available for training, evaluation and supported reruns.

### Failures and corrections

- The accepted backend failed ten new cases. Six intact out-of-profile records were incorrectly available. Four local access refusals lacked the consistent code or cache directive. All ten passed after the correction. The profile tests include a conflicting run ID on the re-bound export and verify it remains invalid.
- The accepted browser failed the sample replacement and signed-zero receipt regressions. A later focused pass verified those fixes and reproduced the missing unsupported-output state. The final test run passed all three cases. The synthetic positive response now carries the exact submitted rounded binary64 identity.
- Ruff initially flagged one response line for length. The formatter corrected it. Prettier initially disagreed because the file write ran from the repository root. Writing and checking from the frontend directory passed. The archived browser-worker preflight refused the archived installation as expected.

### Safety and verification

| Area | Actual result |
| --- | --- |
| Environment | CPython 3.12.10, editable package resolved to this checkout, declared package version 0.2.0rc6, worker fingerprint `646e93d0ceb40232e7f2e6bd6bc16cbbc5b3f61805b58b0a263f59639bd2081d`. The installed environments used the same worker source. |
| Scientific correctness | Full suite passed exact tree class parity and absolute tolerance `1e-12` with zero relative tolerance for original and child. Tests cover all 36 validation rows, reachable leaves, threshold probes and ties. The 36 held-out lookups return 404. The Wine pair still has three disagreements. Both logistic workflows passed. |
| Security and resources | Streaming 8,191/8,192/8,193-byte tests, strict JSON and model identity, evidence corruption, same-origin refusal and capped reads passed. Real loopback tests passed five-second upload timeout, read disconnect, two-slot admission, worker disconnect/exception, immediate overload and later recovery. The numeric reader verifies registered bindings without opening the binary or executing stored source. |
| Historical records | The suite exercised archives including an rc6 child used as a parent. An independent installed-base-wheel read rehearsal preserved logical SQL and all blob hashes across rc6 (3 runs, 10 blobs), pre-7.4 (4 runs, 15 blobs), and 7.4 (4 runs, 17 blobs), with schema 5 and healthy storage. Explorer still uses four queries with no per-row artifact reads. |
| Regression suites | **126 Python passed in 173.56 s**, with historical fixtures enabled and one existing Starlette TestClient warning. **75 Playwright passed in 2.6 min**, including both Playground themes at 360 and 1366 px, axe and the existing application accessibility matrix. The isolated installed base wheel passed real 200% Chromium zoom at 391 effective CSS px, keyboard error focus, and receipt display for positive and negative zero, signed underflow, subnormals and adjacent normal values. |
| Build and packaging | Ruff lint and format, Prettier, TypeScript/Vite and offline uv lock passed. The development, isolated base and ML-extra environments passed dependency compatibility. The wheel built from the sdist matched 11 static files, 5 migrations and the numerical modules. ML extra trained and reran both reference families from the packaged example. The base wheel evaluated both tree exports without scikit-learn. |
| Dependency audit | Offline npm audit reported zero findings. The exact 32 installed development third-party versions showed no findings in the cached December 6 PyPI advisory responses. |
| Skipped | Zero automated tests skipped in the final suites. |
| Unavailable | A live advisory refresh under the freeze and a human screen-reader session. Stage 6 independent installation and participant evaluation remain open. |

### Controlled Windows measurements

Fresh processes used the same interpreter, its dependencies and separate copies of the same archived Wine workspace. A was the accepted 7.4c wheel, B the candidate. Each transport used five warm-ups and 100 timed paired-comparison requests with nearest-rank p95. Values are cold / median / p95 in ms. Cold is the first request on the transport and can benefit from OS caching.

| Run | In-process | Loopback |
| --- | ---: | ---: |
| A repeat 1 | 40.40 / 8.33 / 11.24 | 41.18 / 11.40 / 18.40 |
| A repeat 2 | 48.60 / 10.07 / 16.24 | 21.24 / 9.85 / 12.82 |
| A | 43.02 / 10.19 / 17.52 | 29.87 / 11.23 / 17.77 |
| B | 48.51 / 10.24 / 21.68 | 19.23 / 12.02 / 19.56 |
| B | 95.68 / 12.73 / 19.88 | 28.43 / 12.16 / 18.84 |
| A | 42.96 / 12.28 / 16.16 | 17.13 / 13.40 / 17.98 |

The same build showed tail variation. The candidate crossed neither transport's 25 ms warm p95 investigation threshold in these runs. The earlier outlier remains an open investigation and these samples establish no cause.

| Playground operation on installed base wheel | In-process cold / median / p95, ms | Loopback cold / median / p95, ms |
| --- | ---: | ---: |
| Metadata | 11.02 / 8.11 / 12.43 | 10.58 / 9.35 / 14.94 |
| Prediction | 8.91 / 12.63 / 19.09 | 9.39 / 9.26 / 15.46 |
| Rejection while both upload slots are held | — | 1.89 / 2.19 / 3.49 |

The first accepted metadata response after a disconnect took 9.44 ms. Two loopback clients ran 40 requests each at the 8,192-byte body cap against ordinary evidence. Peak traced Python allocation was 937,581 bytes and process lifetime peak working set was 68,071,424 bytes.

In a separate in-process fixture, 30 timed ordinary metadata requests measured 16.56 ms median and 24.55 ms p95, using 0.531 CPU seconds across cold and timed calls. Adding 10,000 unrelated artifact metadata entries to the disposable run measured 54.14 ms median and 77.35 ms p95 with 1.641 CPU seconds. Using the same metadata-heavy run view with a bound 8 MiB snapshot, 1 MiB manifest/split/prediction records and a 64 KiB export gave 289.01/358.02 ms median/p95 for metadata and 296.10/363.79 ms for prediction (12 timed calls each, 3.766/3.672 CPU seconds including cold). The fixture increased byte sizes with whitespace and preserved the held-out rows. Two concurrent requests in four calls peaked at 108,760,496 traced Python bytes and 196,894,720 process lifetime working-set bytes. These stress measurements expose the cost of materializing unrelated metadata and repeated bounded evidence parsing. A scoped metadata projection and any parsing changes require separate evidence and review. No cache or capacity change was needed for this checkpoint.

Synthetic 13-, 64- and 256-feature forms passed keyboard correction and overflow checks at 360 px. Test observation from navigation to mounted fields was 164, 170 and 181 ms after navigation returned. Edit automation through two animation frames took 42, 55 and 71 ms. Chromium reported roughly 5.25, 4.58 and 6.05 MB in used JS heap. These are single observations with browser scheduling and automation overhead. DOM tab order grows with field count. Grouping and an error summary are worth evaluating when a real adapter needs those sizes. The synthetic results confer no model qualification.

### Architecture and review

[Adapter extension contracts](architecture.md#adapter-extension-contracts-for-future-stages) describe reusable transport, metadata, output discriminants, receipts and the classification-specific work needed for a new adapter. The [navigation proposal](navigation-proposal.md) identifies the current workflow gaps and proposes context-aware routes without a navigation implementation. [Installed-wheel screenshots](images/playground-qualification/README.md) cover both themes at desktop and mobile sizes, plus sample recovery.

Implementation commits are `4ed325a` (profile and API) and `3a6fcac` (dashboard and browser tests). Local main and `v0.2.0rc6` remain at `e2efaf9`. The reviewed tree training profile is intentionally specific to the tested environment. Logistic inference remains withheld with both documented counterexamples. Stage 7.5, logistic remediation and website integration await separate approval.


## 2026-12-07 · Stage 7.4e scalability qualification

Started from `1091b72` on `development/stage-7`. Playground now retrieves only the artifact names declared by trusted adapters. It retains all run parameters and metrics for eligibility and reads the run, dataset and artifact registrations from a single short SQLite transaction. Verified evidence processing happens after the connection closes. Manifest and split parsing now happens once per inference. The CSV snapshot uses one incremental decoding and row traversal for structural checks, observed classes, and collection of permitted numeric values. Digest and binding checks, exact held-out exclusion, model qualification and parity remain mandatory.

The Saved artifacts view mounts up to 50 entries with accessible previous and next controls and explicit ranges. Preview and download still use the same evidence URLs. Public run details still transmit the complete artifact metadata collection. [Desktop](images/stage-74e/artifacts-dark.png) and [mobile](images/stage-74e/artifacts-light.png) show the installed wheel on page two of the synthetic 10,000-entry fixture.

### Before and after

The existing 7.4d stress harness ran before code changes and reproduced elevated workload cost. Its first repeat reported metadata p95 5.35 ms ordinary versus 31.85 ms at 10,000 extra entries and 153.49 ms near-limit prediction p95. The complete controlled bands below were collected after the changes, using the frozen baseline and candidate in alternating fresh processes. The initial repeat did not establish the entire matrix or final acceptance bands before implementation.

| Workload | Accepted baseline | Stage 7.4e |
| --- | ---: | ---: |
| Ordinary metadata in-process p95, two blocks of 100 | 6.24–6.61 ms | 5.26–5.54 ms |
| Metadata p95 with 10,000 extra entries, two blocks of 100 | 37.81–40.44 ms | 4.96–5.00 ms |
| SQL SELECT statements and artifact rows at 10,000 extra entries | 5 SELECTs, 10,007 artifact rows | 5 SELECTs, 6 artifact rows |
| Peak traced allocation for an instrumented ordinary artifact-heavy metadata request | about 5.08 MB | about 0.25 MB |
| Near-limit prediction, 12 timed calls per batch | 178.05–187.09 ms p95 | 56.47–59.62 ms p95 |
| Near-limit prediction process CPU time, cold and timed calls | 2.23–2.30 s | 0.70–0.72 s |
| Two simultaneous near-limit requests, Python traced peak | 63.03–108.77 MB | 23.14–24.84 MB |
| Process lifetime working-set peak from the near-limit harness | 150.88–195.38 MB | 98.78–99.59 MB |
| Browser synthetic artifacts, one observation per build | 10,000 mounted rows, 1,680 ms to first visible row | 50 mounted rows, 252 ms to first visible row |

The indexed lookup used both `run_id` and `name`; the accepted lookup used `run_id` alone. The ordinary six verified logical reads totaled 33,614 bytes and excluded `model.pkl`. Regression counters measured two to one manifest parses, two to one split parses and two to one CSV traversals. The separately instrumented stress sequence attributed 1,345 ms total to the combined snapshot scan and digest region, 287 ms to hashing calls, 145 ms to manifest/split read and parse, and 14 ms to JSON response serialization. These measurements span multiple workload cells, overlap by design, and are excluded from headline timings. Near-limit nearest-rank p95 is the maximum of each 12-call sample.

The installed base wheel recorded ordinary loopback prediction p95 4.97 ms, metadata 4.60 ms, overload 1.17 ms and recovery after upload disconnect 4.18 ms. Two clients each completed 40 capped body requests on ordinary evidence with 737,044 traced peak bytes. The established 25 ms threshold applies to the ordinary Wine investigation workload.

A supplemental full metadata/evidence matrix gave near-limit prediction p95 of 179.39 ms accepted and 55.63 ms candidate with ordinary metadata, and 206.57 ms accepted and 78.76 ms candidate with heavy metadata. The candidate heavy cell was noisier in this run. Across six cycles of four requests with two clients, sampled candidate working set stayed between 76.82 and 77.67 MB. Traced live allocations fluctuated between 87 and 174 KB; the short measurement does not establish long-session behavior.

### Broader workload measurements

| Seeded synthetic runs | First page p95 | Deep page p95 | Broad search p95 | Metric-key p95 |
| ---: | ---: | ---: | ---: | ---: |
| 200 | 4.95 ms | 4.81 ms | 4.84 ms | 3.16 ms |
| 1,000 | 6.52 ms | 6.66 ms | 6.84 ms | 4.40 ms |
| 10,000 | 35.90 ms | 56.86 ms | 47.59 ms | 17.16 ms |

A tall three-column CSV at 104,857,591 bytes imported in 2.07 s. Profile median was 12.32 s and histogram median was 3.77 s, each based on two timed calls after warm-up. Two concurrent profiles completed in approximately 25.8 s each. Explorer p95 in that mixed batch was 207.43 ms, compared with 4.13 ms without concurrent profiles. The mixed-load observation comes from one batch. It warrants controlled attribution before changing scheduling. A change to worker scheduling or overload policy needs separate approval. Deep-page cost warrants a query-plan study before proposing indexes or changing the public API. See the [issues register](ISSUES.md).

The [local benchmark](../scripts/measure_scalability.py) measures on disposable copies. The [100-sample blocks](performance/stage-74e-artifacts.jsonl) preserve raw ordered observations. [Collection and dataset samples](performance/stage-74e-broader.jsonl) include the mixed profile run. Candidate comparisons include installed-wheel near-limit checks and editable-process artifact timings. Browser arrival timings include test automation and request transfer.

### Verification

- Initial regressions failed for unrelated artifact rows, duplicate manifest/split parses and duplicate CSV traversal. Each passed after the changes. The first large-browser test targeted the wrong detail route. After correcting the fixture, it failed with 10,000 mounted rows and passed after pagination.
- Python passed **129 tests in 91.95 seconds** with historical fixtures enabled. Playwright passed **76 tests in 1.7 minutes**. No automated skips were reported. The suites cover scoped rejection, scientific parity and recorded comparisons, corruption, body limits, origin and Host safety, cancellation, concurrency, keyboard navigation, theme and responsiveness checks. The archived browser worker was refused in the environment preflight as expected. CPython 3.12.10 used the stage worktree and worker digest `646e93d0ceb40232e7f2e6bd6bc16cbbc5b3f61805b58b0a263f59639bd2081d`.
- Ruff, Prettier, TypeScript, production build, uv lock and installed environment checks passed. An initial long line was corrected by the formatter. Offline npm reported zero vulnerabilities and 32 exact installed Python versions had zero findings in cached December 6 PyPI records. Live advisory refresh and human screen-reader testing remain unavailable.
- Offline sdist and installed wheel verification matched 11 static files and five migrations. The ML-extra wheel trained and reran both reference models. The base wheel used the two qualified tree exports without scikit-learn. Archived rc6, pre-7.4 and 7.4 copies preserved schema 5, logical SQL and 10, 15 and 17 original blob hashes, respectively. The four-query Explorer and zero per-row artifact reads held. Logistic inference remains withheld.

Local code commits are `62dadd1`, `ca6cd03` and `528e3ab`. The GitHub freeze remains active, and Stage 6 independent installation and participant evaluation remain open.

## 2026-12-08 · Stage 7.4e R1 measurement and attribution

The R1 benchmark ran on December 7 against the installed wheel verified against accepted checkpoint `6f637da`. The [baseline record](performance/stage-74e-r1.md) contains workload definitions, raw evidence, observed bands, proposed gates and separate owner decisions. The loopback soak completed 20 cycles and 1,800.093 seconds. Mixed-load Explorer latency reproduced on real loopback and in-process. Parsing-only pressure reproduced the slowdown, while digest-only scans stayed near idle. The sampled limiter showed no sustained queue. SQL replay identified separate scale costs in Explorer and the experiment catalog. The power-state transition divides the initial and post-soak timing periods.

R1 changed benchmark tooling and documentation only. The [19-issue register](ISSUES.md) retains unresolved findings and verified resolution scopes. The production diff against `6f637da` is empty. Frozen refs remain at `e2efaf9`. Approval of the committed baseline and remediation scope is required before R2. R3 and Stage 7.5 remain unauthorized.

## 2026-12-08 · Stage 7.4e R2.1–R2.2

R2 started from accepted R1 checkpoint `f20782c`. `b516df8` optimized exact CSV observation and page-scoped queries. `d474215` added nearer-end deep pagination. `a7df855` and `ce3c305` corrected the differential fixture. `dd22db2` recorded approval boundaries and the separate [compact detail, accessible large-form and scheduling designs](performance/stage-74e-r2-designs.md).

The [R2 qualification record](performance/stage-74e-r2.md) includes ordered loopback samples, test failures and fixes, independent worker traces and explicit acceptance results. The indicated deep-page and experiment catalog improvements passed. The 11 s tall-profile, 100 ms mixed responsiveness and idle-band gates did not pass. Wide and small CSV timing remains open for full qualification. Focused mixed-resource cleanup passed and sustained qualification remains open.

Python passed 133 tests and Playwright passed 76. Installed accepted and candidate wheels produced byte-identical differential outputs. Scientific, compatibility, evidence integrity, lint, build and offline dependency checks passed. Installed-wheel checks preserved existing archives and the held-out partition boundary. Schema 5, four Explorer queries and frozen refs at `e2efaf9` were verified. Logistic inference remains withheld. R2.3–R2.5, R3 and Stage 7.5 await separate approval. Stage 6 independent installation and evaluation remain open.

## 2026-12-08 · Stage 7.4e R2.5a continuation

The owner accepted the measured R2.2 scope at 8717dd2 and retained the verified R2.1 changes with its performance gates open. The [R2.5a record](performance/stage-74e-r25a.md) compares four scheduling modes on disposable copies, with ordered raw records, external-power repeat and a matched-temperature confirmation. Both admitted profiles finished. Process isolation measured 4.19 ms Explorer p95 versus 285.01 ms current, and is recommended for separate production review. Tall profile and idle targets remain open. The short cleanup and worker exit tests do not close retained-memory qualification. Middle-offset discovery and the single-large-experiment caveat remain visible.

The [final R2.3/R2.4 design package](performance/stage-74e-continuation-ui.md) contains desktop/mobile wireframes, state and focus journeys, API mapping and acceptance criteria. It also describes workload states consistent with supported backend semantics. The 19-issue register remains intact. Focused discovery and run-identity tests passed 18/18. R2.3, R2.4, R2.5b, R3 and Stage 7.5 await separate approval. Stage 6 independent installation and evaluation remain open.

## 2026-12-08 · Stage 7.4e R2.3–R2.4 and R2.5b.0

R2.3 added compact Run Detail and verified artifact pagination while keeping the two full API representations and SDK behavior. It preserves run/page context in History and Lineage. Compact detail was 1,250 bytes against 1,191,205 legacy bytes in the fixture with 10,000 extra registrations. The trained tree browser repeats improved large-page readiness and retained an ordinary-ready-time caveat.

R2.4 added metadata-driven feature jump, linked errors and edited-field indicators. The synthetic 13/64/256-field journeys reached named inputs and errors in three interactions, preserving exact drafts and the recorded/computed separation. The [qualification record](performance/stage-74e-r234.md) links the real screenshots and ordered samples. The full suites passed 135 Python and 80 Playwright tests, plus installed base/ML, archives, accessibility, build and offline dependency checks.

[R2.5b.0](performance/stage-74e-r25b0.md) used disposable Windows worker experiments only. It verified wide exact outputs, overload and disconnect behavior from the prototype record, scoped crash and shutdown recovery, and 180 seconds of retention samples. The 1 MiB cap rejected a valid 2,096,186-byte result. Battery-mode and sustained near-cap qualification remain open, as do idle and tall profile targets. All 19 original issues and two new findings are tracked. Production scheduling, R3, Stage 7.5 and independent Stage 6 evaluation remain separately gated.

## 2026-12-08 · Stage 7.4e worker transport and dashboard review

The owner accepted R2.3 and R2.4 at `d025518`. The continuation added benchmark tooling and documentation only. The [worker review, qualification evidence and raw measurements](performance/stage-74e-worker-remediation.md) compare framed IPC and verified private spill. Both produced the same 626,019,156-byte escaping-heavy result. The existing endpoint and spill probe returned identical 2,096,186-byte profiles over HTTP. Scratch budgets and worst-shaped concurrent workloads still require production qualification.

The battery spill prototype met the mixed Explorer gate at 3.74 ms p95 versus 175.54 ms on the existing endpoint with both profiles complete. Profile plus wide import reached 6.66 ms p95. The first retention attempt had a 70-second sample gap. The repeat qualified before its later gap with 31 minutes 10 seconds of continuous coverage and 140 completed paired cycles. Aggregate private memory was 121.38–121.81 MB. Both worker pairs joined and removed all scratch results. Fresh matched external-power spill testing was unavailable. Production suspend, hard deadline, disk and recovery policies await review.

The exact observer prototype improved the battery median to 12.244 s. Full spill HTTP measured 12.574 s. The <11 s gate remains open. Four alternating ordinary browser pairs with 20 navigations per block showed a compact p95 of 132.1–147.0 ms against 137.4–141.8 ms accepted. Two blocks exceeded the accepted upper bound. All focus and bounded-request probes passed. The [desktop and mobile refinements](performance/stage-74e-r234-refinements.md) await separate approval. The [21-issue register](ISSUES.md) preserves every unresolved issue and the scope of prior verification.

Focused regression passed 20 tests. Ruff and Prettier passed. The accepted production sources, frozen fixture database and main and rc6 refs remained intact. Local review commits include `799a14b`, `8b05f87` and `78b7c70`. The GitHub freeze remains active. Stage 7.4e remains open and Stage 6 independent installation and participant evaluation remain open.

## 2026-12-08 · Stage 7.4e inactive profile worker and focused UX

Started from accepted `4b00aa0`. `56516bc` packaged a separately supervised Windows worker and pinned, schema-verified private spill. It remains inactive behind the existing profile scheduler. `d6f87c0` delivered compact artifact rows, shared top and bottom pagination, exact digest copy feedback, and Playground edit count, failed-sample retry, accessible errors and explicit action/result navigation. `09872ac` recorded installed before-and-after viewports. `b4f72e5` added the controlled qualification tools.

The [qualification record](performance/stage-74e-worker-ui-qualification.md) includes the measured resource and performance limits, failed attempts, exact-output checks, ordered observations, and both themes at 1366 px and 360 px. Python passed 149 tests and Chromium passed 80. Native Chromium 200% zoom, Ruff, Prettier, TypeScript and production build, offline dependency checks, and the installed base/ML wheel and archive integrity checks passed. The exact parser experiment still misses the <11 s gate. The ordinary artifact readiness and repeated idle bands remain open. Mixed Explorer p95 passed at 4.41 ms on external power and 6.13 ms on battery, with both required profiles completing each time.

The installed candidate handled the 626,019,156-byte fixture exactly. Its continuous retention repeat recorded 1,900.391 sampled seconds and 136 exact pairs with separate power segments and clean shutdown. Two earlier attempts stopped on resource admission. The WSL tmpfs test produced actual kernel ENOSPC and cleaned the partial spill. Windows native volume exhaustion, whole-machine suspend/resume and production resource/deadline policy remain open. The worker import, current scheduler and parser boundary, schema 5 and the four-query Explorer budget were verified.

The [22-issue register](ISSUES.md) includes [S7-022 and its Dataset Inspector design](performance/stage-74e-dataset-inspector.md). The GitHub freeze remains active. R3, Stage 7.5 and activation retain separate approval gates. Stage 6 independent installation and participant evaluation remain open.

## 2026-12-09 · Persistent owner review

The [owner review guide](owner-review.md) records the isolated port 8010 workspace, two freshly trained Wine runs, managed shutdown and restart, served asset verification and the proposed RC7 build identity. Tested on accepted application source at ee2c1d3 with version metadata unchanged. Stable refs and workspace boundaries were verified. S7-010 and Stage 6 evaluation remain open.

## 2026-12-09 — Development build identity and isolated owner refresh

S7-010 is implemented and awaits owner-visible acceptance. The installed
owner dashboard on 8010 serves application checkpoint
`c82316edf62475f337381885ac4b1394f98e7166` as `0.2.0rc7.dev1`.
The exact API, browser input identity, and all 12 served asset digests matched
the verified wheel. The backend checks package and content identity at startup.
A browser match compares the executing client's compiled input digest.

The live review now uses the wheel interpreter for the API and its isolated
rerun children. A verified previous wheel from `07cfea5` is retained. Both
runtimes use the existing schema-5 owner workspace. The owner approved this
runtime arrangement after an isolated-Python probe showed that path injection
left the rerun subprocess importing the original editable checkout.

| Gate | Observed evidence |
| --- | --- |
| Regression | Final Python suite 154 passed, including archived RC6 and pre-7.4 fixtures. Final Playwright suite 81 passed, including stale client and drawer keyboard regression tests. |
| Build and packaging | Ruff lint and format, Prettier, TypeScript/Vite, offline lock and dependency consistency passed. Git-free sdist to wheel passed. Both base and ML installations matched provenance. The installed ML wheel also verified from an unrelated Git repository. |
| Rollback | A disposable refresh succeeded. A second rehearsal rejected the candidate after successful activation and verified the previous wheel after rollback. Dataset, dataset-version, run and artifact metadata identities matched before and after. |
| Owner data | The same metadata identity hashes matched before and after the live switch. Storage reported 10 verified blobs and no missing, damaged, unreferenced or temporary files. Both recorded reference prediction views, decision-tree inference and withheld logistic inference were observed in Chromium. |
| Accessibility | Desktop and mobile light/dark disclosure checks and screenshots passed. Collapsed sidebar and native Chromium 200% zoom passed. Whole-page broader axe rules reported the same pre-existing Explorer header, landmark and accessible-name findings on the baseline and candidate. No build-disclosure finding appeared. |
| Dependency audit | Offline npm reported zero vulnerabilities using available local data. The lock differs only in the project version. The prior cached Python advisory evidence covers the same dependencies. Fresh advisories and human screen-reader testing remain open. |

Initial endpoint and inconsistent-marker regressions failed as expected.
The first whole browser run failed the mobile drawer focus test. Closed
disclosure descendants were incorrectly considered targets. After excluding
those descendants and exercising both closed and open drawer boundaries,
the full browser suite passed. A disposable workspace probe first invoked the
CLI module instead of its console entry point. The launcher correctly refused
the absent database. The rehearsal then passed using the console entry point.

All 22 issues remain in the register. The worker remains inactive. Stage 6
independent installation and participant evaluation remain open.

## 2026-12-09 — External audit remediation

S7-023 and S7-026 implementation covers the local authority guard, approved
generic cross-origin JSON contract, standalone browser rejection, Explorer
semantics and build disclosure styling. The candidate application is
`8858fe3`. The issue register preserves all 26 IDs. S7-010 awaits owner
acceptance. S7-024 and S7-025 remain open and separately approved work.

- Direct ASGI missing and duplicate Host fields produced application HTTP 403
  before access. A real loopback test observed parser HTTP 400 for both
  malformed messages, zero HTTP dispatches, and identical workspace database
  bytes. Disposable installed-wheel HTTP checks verified wrong-port denial,
  exact JSON despite an HTML Accept request on the API, and simple-body
  cross-origin rejection. The normal SDK path remained available.
- The first Python pass surfaced an oversized-body test fixture that lacked
  Host. Giving that fixture a valid local authority preserved its original
  HTTP 413 assertion. The full historical-enabled rerun passed 165 tests.
- The broader axe regression initially failed for the identified Explorer
  targets. The first layout attempt still flagged accessible names. The final
  disposable installed-wheel checks recorded zero broader axe findings in
  desktop and mobile, both themes. Collapsed disclosure, keyboard focus and
  native 200% Chromium zoom passed. The keyboard shortcut still works after
  removal of its inline visual hint from the search button.
- Ruff, Prettier, TypeScript/Vite, offline lock resolution, installed Python
  dependency consistency, and offline npm audit passed. The wheel was built
  from the source archive and its installed build manifest matched.
- The disposable managed refresh verified the candidate's assets. A separate
  rehearsal deliberately rejected the running candidate and verified the
  restored wheel and unchanged workspace metadata.
- Human screen-reader testing and fresh advisories remain open. Local
  request policy cannot authenticate a remote caller.

The final Playwright suite passed 82 tests. The managed owner refresh served
`8858fe3` on 8010 with matched build identity and all 12 asset digests.
Dataset, dataset-version, run and artifact identity hashes matched across
the switch. Schema remains 5 and storage verified 10 blobs. Live Chromium
confirmed both reference prediction views, decision-tree inference and
withheld logistic inference. The previous `c82316e` wheel remains available.
S7-023 and S7-026 await owner review.

## 2026-12-09 — S7-024 API contracts and type safety

The documentation-only pilot covered Health, Build and Overview, followed
by straightforward discovery, lifecycle, artifact, profile, recorded prediction,
comparison and Playground declarations. The SDK keeps dictionary returns.
The dashboard uses shared static status types. The existing request
validators and scientific evaluators own runtime behavior.

Before editing, four blocks of 50 warmed loopback GETs per control measured
owner HTTP p95 ranges of 1.39–1.64 ms for Health, 0.94–1.66 ms for Build,
2.34–2.99 ms for Overview and 3.08–3.63 ms for Runs. The live pre-edit
GET corpus stores content digests, statuses, media types and cache directives
under the ignored .cache directory. Historical and write variants use the
existing disposable regression corpus.

The isolated pilot benchmark used a fixed payload per route, 120 requests
per strategy and rotated order. Plain, documented and validated responses
matched byte for byte. The ASGI transport comparison measured these
median/p95 times in milliseconds:

| Payload | Plain | Documentation only | Runtime validation |
| --- | --- | --- | --- |
| Health | 1.443 / 2.058 | 1.363 / 2.356 | 1.497 / 2.442 |
| Build | 1.262 / 2.256 | 1.260 / 1.988 | 1.337 / 2.231 |
| Overview | 1.187 / 2.226 | 1.223 / 2.096 | 1.336 / 2.344 |

The trial included ASGI overhead and did not execute workspace queries.
Traced Python peaks for 20 requests per strategy ranged from approximately
139 to 146 kB. These observations describe the pilot fixture. Runtime
validation remains unapproved and inactive for the new contracts.

The pre-edit pilot test failed on the missing Health response component.
The focused contract tests now pass, including binary media types and
Playground request documentation. Full run detail and both paired prediction
success schemas remain open. The issue register retains 26 unique IDs.

Qualification passed 169 Python and 82 Playwright tests. Ruff, Prettier,
TypeScript/Vite, offline lock and dependency checks, and the offline npm
audit passed. Base and ML wheel installations matched packaged provenance.
The candidate was built from the source archive. A disposable managed
refresh verified the candidate assets before the owner switch.

The old and candidate wheels matched across 36 deterministic disposable
HTTP cases, comparing status, content type, cache/range headers and the
body SHA-256. The fixture exercises running, failed and completed records,
raw values, profile and histogram responses, binary ranges and exact
access rejections. Historical and scientific variants retain the full
regression coverage. On 8010, 23 pre-edit GET response bodies matched
exactly. Build changed only as expected with the new runtime identity.

The first live after-switch p95 blocks exceeded the before-switch ranges.
A matched ABBA repeat on one disposable empty workspace used 150 measured
requests per endpoint in each block. In order Health, Build, Overview, Runs,
the old p95 ranges in ms were 1.09–1.18, 1.14–1.24, 1.73–1.75 and
2.29–2.62. Candidate ranges were 1.10–1.16, 0.91–1.18, 1.80–1.94 and
1.98–2.05. Overview retained a small increase in the repeat. The two
workloads differ and these observations do not establish the cause.
No strict statistical latency acceptance band was fixed before this
checkpoint. Existing query-budget and per-row artifact-read gates passed.

The owner runtime on 8010 serves candidate 9c2267d with all 12 served
asset digests verified. Dataset, dataset-version, run and artifact identity
hashes matched across the managed switch, and schema 5 storage verified
10 blobs without faults. Chromium verified both reference prediction
views, qualified tree inference and withheld logistic inference.
The previous 8858fe3 wheel remains the rollback runtime.

## 2026-12-09 — Stage 7 completion packages 1–3

The pre-edit loopback corpus measured four blocks of 50 requests per operation
and recorded response hashes. The acceptance band was fixed before production
edits at 125% of the highest pre-edit block p95 plus 1 ms to allow for local
scheduling and timer variation. In route order Health, Overview, Explorer,
full detail, compact detail, predictions, paired page and paired row, the
limits were 5.03, 7.94, 11.19, 20.66, 20.59, 16.42, 19.18 and 23.04 ms.
Raw values and exact limits are in the ignored
`.cache/stage7-completion-before.json` file.

The first contract regression identified all three missing response schemas.
The browser regressions reproduced the missing visible shortcut and selected
run links. The browser preflight caught stale rc6 distribution metadata in
the editable environment. Reinstalling the current checkout offline restored
the expected development identity without changing project dependencies.

The OpenAPI inventory documents 31 approved operations plus the existing
storage check. Dashboard routes carry validation and comparison context
through browser history. Prediction counts use the verified matrix, and
Playground sample links load through the validated prediction endpoint.
The sidebar uses the existing theme and command palette with selected-run
analysis links. See the issue register for the candidate-only deferrals.

Qualification passed 165 Python tests in the full suite plus the four
archive cases supplied separately (rc6 and pre-7.4). Playwright initially
passed 83 of 84. Axe identified a visible-label mismatch on the search
button. Moving the shortcut hint outside the button restored all 84 tests
without changing the regression. A final dataset-link spacing correction
passed the five focused browser tests and a fresh TypeScript/Vite build.
Ruff, Prettier, offline lock and dependency checks and offline npm audit
passed. The Explorer four-query and zero per-row artifact-read tests passed.

The wheel built from the source archive installed offline with base and ML
dependencies. The 36-case deterministic wire corpus matched byte for byte,
including existing access rejections. Eight loopback response hashes also
matched the pre-edit corpus. Their candidate p95 maxima in route order
were 2.88, 3.65, 4.80, 8.46, 8.45, 7.73, 8.83 and 8.97 ms, all within
the pre-edit bands. The final frontend-only wheel passed a second disposable
managed refresh and installed scientific checks. Both Run Detail variants
decoded against their documented shapes. The reference pair has 36/36 and
33/36 correct, 36 unscored held-out rows and three label disagreements.
Decision tree inference remains qualified and logistic inference withheld.

The managed owner refresh serves fd15dc0 on 8010. It verified 12 served assets
and preserved workspace identity. Storage is healthy on schema 5 with ten
verified blobs. Runtime 0972cad is the immediate rollback and the accepted
9c2267d slot is retained. Port 8000 was untouched. Both frozen refs remain at
e2efaf9. Viewport screenshots in both themes at 360 and 1440 pixels are in
the ignored .cache/stage7-completion/live folder. Stage 6 evaluation, the
named candidate deferrals, worker activation and wide-data qualification
remain open. Stage 7.5 planning is the next task after owner review.


## 2026-12-09 — Stage 7.5 Model Registry and Explainability

The initial test failed because the registry API did not exist. Pre-edit
controls used 200, 1,000 and 10,000 disposable registered runs. First-page
bands were set at 6, 8 and 12 ms. Playground, Predictions, model detail and
decision path bands were 9, 7, 14 and 14 ms, respectively. The first registry
query exceeded the 10,000-entry band. Paging before projecting metadata
brought the representative p95 observations to 3.15, 4.11 and 11.65 ms.

The registry derives stable references from completed run, artifact name
and registered binary digest. The list reads metadata with two SQL selects.
Qualified tree explanations reuse verified validation features and the
same traversal used for inference. Existing binary artifacts and stored
source stay opaque during registry and explanation requests. The fitted
tree path, held-out exclusion, shared admission and metadata-only listing
have focused regression coverage.

Training Studio depends on using ordinary tracked runs, declaring recipe and
dataset version, and registering required fitted artifacts before completion.
Profile worker activation retains its existing qualification gates. All
26 issue records and open performance or evaluation criteria are retained.

Final qualification passed 171 Python tests with rc6 and pre-7.4 archives
and 86 Playwright tests. The new browser fixture assertions account for
completed reruns created earlier in the suite. Both Registry journeys
passed axe. Ruff, Prettier, TypeScript/Vite, offline dependency checks and
base and ML wheel checks passed. All 36 existing wire cases matched.
The four-query Explorer budget and zero per-row artifact reads held.
An actual held-out row returned 404 on the disposable installed runtime.

Installed loopback p95 maxima were 7.62 ms for model detail and 6.73 ms for
decision path, both below 14 ms. Playground measured 7.08 ms against 9 ms
and Predictions 4.16 ms against 7 ms. The local 8010 refresh serves
8cc573f with 12 verified assets and ten healthy blobs on schema 5.
The managed switch preserved workspace identity and retained fd15dc0 for
rollback. Main and v0.2.0rc6 remain at e2efaf9. Viewport captures are in
`.cache/stage75-final/live`. Stage 7.5 is ready for owner review.


## 2026-12-09 — Stage 8 Training Studio

Studio runs decision-tree, batch logistic and SGD log-loss classification on
eligible imported CSV snapshots. The versioned evidence retains original class
labels, requested feature order, deterministic stratified partition membership
and validation predictions. The worker fits scaling on training rows only.
SGD records actual train and validation accuracy and log loss at completed
epochs. The held-out partition stays unscored.

Stage 8 uses schema 5. An internal ownership event and configuration claim
reserve the single Studio job. A Windows Job Object enforces a 512 MiB
process and job ceiling, prohibits additional child processes and kills the
worker on owner loss. Native thread pools use one thread and the job
deadline is 120 seconds. The supervisor waits for worker exit before
releasing capacity. Only the installed recipes run. Shared input is bounded
to 8 MiB and cleaned up by Windows handles. Output limits are 2 MiB of
evidence and 4 MiB for the opaque fitted model. No worker scratch files
are needed. Studio accepts at most 10,000 rows, 256 source columns, 64
selected features and eight classes with at least ten rows per class.

Before production edits, frozen controls used the 200, 1,000 and 10,000-run
fixture (Explorer caps 7, 7 and 12 ms and Registry caps 6, 8 and 15 ms).
Playground and Predictions caps were 9 and 7 ms. The Studio control target
was 50 ms for polling and 250 ms for start/cancel. The initial route tests
failed with HTTP 404. An early Windows cancellation test found a stuck
duplex transfer. Bounded shared input and sentinel-aware output waits
replaced that transport. The profile worker remains inactive.

Qualification passed 177 Python and 87 Playwright tests. The final Registry
evidence wording also passed 12 focused Python and three browser tests.
Offline lock, npm audit, style, production build, base and ML wheel installs
and the 36-case existing wire comparison passed. The latest 10,000-run
Explorer and Registry p95 were 7.70 ms and 11.37 ms. Explorer still uses four
queries. Registry listing reads zero blobs.

The disposable installed wheel trained the 1,200-row binary sensor dataset
with the tree and 30-epoch SGD. Both scored 100% validation accuracy and
1.000 macro-F1. Repeating the tree preserved exact partitions and row
predictions. Batch logistic trained a separate 180-row, three-class kiln
dataset and scored 100% accuracy and 1.000 macro-F1. In the largest tested
case, the depth-five tree graded 2,000 validation rows at 75% accuracy and
0.666667 macro-F1. The 7,120,253-byte fixture had 10,000 rows, 64 selected
features and eight labels and completed in 3.61 seconds. The first capacity
harness incorrectly expected perfect accuracy. Independent row counting
confirmed the actual value. Polling p95 stayed below 5 ms and the installed
cancellation request took 3.31 ms.

The owner refresh serves 9205ff2 on 8010 with 12 matching assets, schema 5
and ten healthy blobs. Disposable training fixtures stayed outside the
owner workspace. Build 8cc573f is the verified rollback. The main and RC6
references remain e2efaf9 and port 8000 was untouched. Screenshots of real
disposable runs are in the ignored .cache/stage8-candidate/screenshots
folder. Studio evidence has its own validation view. Existing paired
comparison, verified rerun, inference and explanation qualifications keep
their established recipe scope. Stage 8 awaits owner review.

## Stage 9 pre-edit checks

At accepted checkpoint `1a50cd9`, two runs of the existing discovery and
analysis harness returned the following p95 measurements in milliseconds.

| Check | Prior band | First | Second |
| --- | ---: | ---: | ---: |
| Explorer at 200 runs | 7 | 4.014 | 4.094 |
| Explorer at 1,000 runs | 7 | 4.405 | 6.213 |
| Explorer at 10,000 runs | 12 | 11.979 | 8.382 |
| Registry at 200 runs | 6 | 4.397 | 4.516 |
| Registry at 1,000 runs | 8 | 4.778 | 5.529 |
| Registry at 10,000 runs | 15 | 19.122 | 22.342 |
| Playground | 9 | 8.583 | 8.127 |
| Predictions | 7 | 5.863 | 5.319 |

The Registry miss predates Stage 9 production edits. Its 15 ms target
remains open. The query and blob-read budgets remain unchanged.

The new Windows probes initially saw two harness failures because the
Windows virtual-environment Python launcher tried to start another
process inside the one-process Job Object. The supervised probes now run
the base Python executable directly. The deadline probe passed before
and after that correction. All nine Studio tests then passed, including
the three enforcement probes. Deadline expiry uses an injected 1.5-second
deadline through the same supervisor path as the 120-second default.

Ollama 0.40.13 and three local model manifests were detected. The host
has active default network routes. There was no verified isolated
Windows environment for an offline Ollama generation. Cloud-disabled
startup logs alone do not qualify that check. No prompts were submitted.

### Stage 9 matched baseline

Frozen before production edits at `97c6c60`. Two matched harness runs
gave 17.005 and 19.321 ms p95 for the 10,000-run Registry. Keep the
absolute 15 ms target open. The candidate must preserve zero Registry
listing blob reads and the four-query Explorer budget. Reuse the same
Windows interpreter, seeded dataset and warmup. Alternate baseline and
candidate process order across three pairs. For the 10,000-run Registry,
require the median paired p95 increase to stay within both 4 ms and 25%
of baseline. Investigate a miss before qualification and retain raw
observations. Other route bands remain recorded above. No Registry
optimization is included.

### Stage 9 gated candidate

Backend `7faaebb` and dashboard `72c1f7d` implement the controlled
language-generation workflow, advisory pattern inspection, history,
comparison and exact/normalized reference results. The controlled runtime
recorded two chunks forming an exact output of `" OK "` and reported two
output tokens. Against `"ok"`, evaluation recorded zero exact and one
normalized match out of one evaluated reference. These are fixture data.

Python reported 188 passed and two skipped. The archived RC6 rehearsal
ran with the installed RC6 interpreter on a disposable copy. Both skipped checks require an archived pre-7.4 workspace, which was not configured. A focused rerun after the model-blob screening change
reported 20 passed. Playwright reported 89 passed, including light/dark
mobile axe checks and desktop/mobile viewport captures. Ruff, Prettier,
TypeScript/Vite, offline lock and dependency checks, and the installed
base and ML wheel smoke passed. Build `72c1f7d` verified matched with
schema 5. The original 41 OpenAPI routes and seven additive Laboratory
operations passed the exact inventory test. An initial regression run
caught missing Laboratory schemas and the old inventory expectation.
The final check retains exact coverage of both groups.

Paired Registry p95 at 10,000 runs was 14.617→18.468, 15.669→14.486 and
17.698→16.521 ms. The median paired change was −1.177 ms and passed the
non-regression band. The original 15 ms absolute target remains open.
The small-load controls varied and exceeded the inherited absolute bands
in some baseline and candidate cells. The candidate's 200-run Explorer
measurements were 7.916, 6.460 and 7.414 ms against 7 ms. No discovery
query or Registry listing path changed. The existing Explorer
constant-query regression passed.

The installed Ollama executable reported 0.40.13. The disposable
dedicated instance passed loopback listener/executable ownership, whole
Job Object termination and port-conflict checks. No model was loaded.
DeepSeek Coder 6.7B, Gemma 4 12B and Qwen3 8B manifests were present with
missing main weight blobs. The offline probe also correctly refused the
host's active network routes. No real generation, context-boundary
qualification with an installed model or active-model resource
measurements were available. See [the qualification procedure](llm-laboratory.md).
Live generation remains gated. Port 8010 still serves `9205ff2`.

### Stage 9 Qwen qualification checkpoint

The owner's Qwen2.5 0.5B Q4_K_M download was found in the user-profile
model store. The configured C:\AI\Ollama\models store is separate. The
397,807,936-byte weights and all five other referenced blobs matched
their SHA-256 descriptors. The dedicated Ollama 0.40.13 process returned
registry digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
The locally rewritten manifest has SHA-256
`6467b5fd1dd41b31569d53f7286b0db4250515449471171370b38a96ba2216fc`.
The pinned-format discovery regression initially failed on that identity
distinction and passed after validating the embedded original manifest.
The updated probe verified owned loopback startup, metadata and process
tree exit without submitting a prompt. The independent Ollama server on
11434 remained running.

The host has active IPv4 and IPv6 default routes. The offline preflight
refused generation before any prompt was sent. No approved isolated
Windows guest or native descendant-wide egress boundary was available.
Real output, context-boundary and lifecycle checks under model load,
resource measurements and native activation remain open. No allowlist
entry was added. No network settings, model files or owner workspace
records were changed.

Final candidate verification reported 191 Python tests passed, including
both tests copied from the recovered pre-7.4 archive and the archived RC6
checks. All 89 Playwright tests passed, with four Laboratory screenshots
under the ignored .cache/stage9-qwen-candidate/screenshots directory.
Ruff, Prettier, TypeScript/Vite, offline lock verification and installed
dependency consistency passed. The verified ML wheel at `83d59e9`
matched build identity and schema 5 on a disposable real-loopback
rehearsal. It discovered Qwen, returned advisory inspector findings,
and refused generation before creating a run.

The 29 issue records, the 15 ms Registry target and the outstanding
small-load performance findings remain recorded. Owner port 8010
continues to serve `9205ff2`. Main and RC6 remain at `e2efaf9`.

### Stage 9 owner-run offline harness

The PowerShell entry point and bundled Python probe prepare a local,
bounded qualification run with the installed Qwen model. An online
invocation correctly returned exit 1 and saved the blocking Wi-Fi and WSL
interfaces before any runtime generation. A separate metadata-only
startup verified diagnostic capture, aggregate Windows Job Object CPU and
peak commit accounting, and cleanup of the dedicated tree. Its startup
observations are not measurements under an inference workload. The 14
focused Laboratory and Windows Studio tests passed. The model allowlist,
owner build and pending loaded-runtime and persistent isolation gates
remain unchanged.

### Stage 9 console reporting and native isolation preflight

The accepted owner result remains untouched, including its missing
console log. The wrapper now creates a log before invoking Python and
records the exit code even when the child emits no output. Windows
PowerShell fixture regressions passed for silent success and silent
failure. A connected-host check also recorded exit 1 and zero runs.
The wrapper and Laboratory focused suite passed 13 tests. The current
Windows session is unelevated. No system filtering, loopback exemption,
production generation or owner refresh was applied. The dedicated
identity trial requires explicit approval and an elevated session.

### Native isolation trial preflight

Owner approval covers a temporary trial for the dedicated identity only.
The unelevated Windows preflight verified that a newly created,
zero-capability AppContainer token could run a Windows control process
and the installed Ollama executable's version check. Each process was
assigned to a Job Object before resuming, exited, and had its disposable
profile removed. A normal client reached a disposable loopback listener,
while the zero-capability AppContainer client was blocked. That result
identifies a required loopback policy step. It does not qualify external
IPv4, IPv6, DNS, descendant behavior or Ollama inference with that policy.

No firewall rules or exemptions were applied. The process token has
medium integrity and its Administrators SID is deny-only. The next
trial needs an elevated execution surface to apply, test and remove only
the dedicated identity's temporary policy. The runtime allowlist remains
empty. Port 8010 continues serving the verified Stage 8 build.

### Administrator-run Stage 9 isolation trial

The trial runner is prepared for owner execution. It refuses a
non-elevated context. The unelevated default-loopback control passed
again. The focused wrapper, policy checks, Studio and Laboratory suite
passed 18 tests. The elevated Windows policy, broker DNS behavior and
restricted Qwen run have not been exercised in this session.

The trial installs a temporary rule and loopback allowance only for a
fresh sandbox SID, with a saved rollback record. It stops before
generation if the effective policy, required loopback traffic,
IPv4/IPv6/DNS probes or descendant identity cannot be verified.
The persistent owner workspace and existing Ollama service stay outside
the sandbox. The live model allowlist remains empty.

### Stage 9 address-filter serialization correction

The elevated owner trial stopped before generation with
`ValueError: 'value' does not appear to be an IPv4 or IPv6 address`.
Windows PowerShell 5.1 reproduced the same traceback from a serialized
address array wrapped in an object with `value` and `Count` keys.
The failed run did not save the original policy object. A read-only
Windows Firewall COM query supplied representative IPv4 dotted-netmask
and IPv6 prefix and range strings. The exact trial rule was already
removed when inspected.

The verifier now projects explicit address strings and normalizes only
valid address intervals. It records the policy observation before
checking exact coverage, sandbox identity and filter settings. Wrapped
arrays with invalid counts, named address aliases, mixed-family ranges
and changed coverage still fail closed. Seven focused tests passed.

Read-only cleanup checks found no matching rule in ActiveStore or
PersistentStore, no SID in the loopback exemptions, no AppContainer
profile or registry mapping, no scratch directory and no live trial
Job Objects. No listener remained on 11439. The separately managed
Ollama listener on 11434 remained PID 9652. No elevated rollback was
required. The corrected elevated run is still pending.

### Stage 9 AppContainer report transport correction

The second elevated run verified the scoped policy and IPv4/IPv6 host
controls, then failed before consuming any reports or submitting any
prompt. The old runner did not collect the restricted process exit codes.
The result directory contains an empty loopback log and no sandbox
network observations. The two policy stores, loopback exemptions,
profile, scratch directory, named jobs and port 11439 were checked and
showed no residual trial resources. Independent Ollama still listened
on 11434 as PID 9652.

A local reproduction with the same restricted PowerShell launch exited
with code 3. It waited for a marker inside an AppContainer-specific TEMP
directory while the supervisor wrote that marker at the scratch root.
The fixture also showed a transient helper PID could appear ahead of
the actual child. An initial atomic rename approach was denied in the
sandbox. Explicit scratch paths, write-completion markers and ready
records bound to verified parent and child PIDs now govern the exchange.
The production runtime log uses the same explicit scratch path.

Four no-network AppContainer cases exercised successful report creation,
a child exit, a denied write and a timeout with confirmed cleanup. The
success case also confirmed compiler startup, the model directory and
home environment, and launcher log collection. Diagnostic reads are
bounded and retain missing report states and exit codes. The 15 focused
tests passed. No elevated policy or generation was exercised in this
correction. The earlier elevated run remains a failed isolation trial
and live generation stays disabled.

### Stage 9 native telemetry groundwork

The read-only inventory confirmed the WFP 5157 and DNS Client event
schemas. The current Windows token could not read Pktmon state or the
connection audit setting. Effective encrypted DNS transport, event
continuity, interface coverage and dual-stack UDP controls are still
unqualified. Added isolated evidence checks with focused regressions.
The existing isolation trial and production generation gate remain
unchanged. No elevated execution, system configuration change or
owner refresh took place.

### Stage 9 native telemetry review outcome

The DNS Client manifest showed query and client identity fields in
encrypted-query events 8043 and 8044. Socket events 60101 and 60102
showed socket tuples and a reference context. No verified mapping
between those observations was established for shared encrypted
resolver flows. The verifier now rejects missing request correlation
or socket-level evidence. The native capture was not executed and
live UDP or DNS isolation remains unverified. The native online
investigation stops at this gate. See the Laboratory guide for the
offline-only proposal requiring separate review.

### Offline Laboratory pre-edit performance gates

Frozen before implementation at b519999. An offline verification
sample must complete within 100 ms p95 on this Windows host. A probe
with no valid result by 500 ms is inconclusive. A native snapshot
and a 250 ms polling cadence avoid spinning up PowerShell and give
a bounded fail-closed path if native calls become unresponsive.
Qualify an idle monitor over at least 30 seconds with process CPU
at most 2% of one logical core, incremental peak private commit at
most 16 MiB, and at most four scheduled polls per second. Compare
with the same process at rest. Latency uses monotonic timestamps.

For a controlled network transition, require the worst observed
detection interval at most 1 second, detection to confirmed Job
Object exit at most 3 seconds, and combined interval at most 4
seconds. These are qualification ceilings for the observed cases,
not guaranteed isolation or delivery deadlines. Record independent
transition timestamps and any uncertainty. Preserve the existing
15 ms Registry absolute target, its recorded small-load misses,
the four-query Explorer budget and zero per-row artifact reads.
Compare unchanged controls using the existing harness if touched.

### 2026-12-10 — Offline Laboratory candidate and activation hold

The implementation at `d9a7965` adds explicit offline readiness, continuous
checks during execution, dedicated runtime cleanup, durable admission and
accessible status messaging. The installed-wheel candidate is `cfa4be4`.
The native allowlist remains empty. All previous issues and failed native
trial evidence are preserved.

- The final Python suite passed 213 tests with the archived fixtures
  configured. Chromium passed 90 tests, including keyboard readiness and
  axe checks at mobile and desktop widths in both themes. Ruff, TypeScript,
  Prettier, offline wheel build and offline dependency checks passed.
- The installed candidate refused online readiness with HTTP 409 and
  persisted no experiment. The locally installed executable, Qwen manifest
  and every referenced blob matched the qualified digests before any
  generation. Eleven served files matched the installed bytes on loopback.
- The disposable wheel rehearsal served `9205ff2`, then `cfa4be4`, then
  `9205ff2` again. Both synthetic datasets survived byte-for-byte and schema
  remained 5. The owner endpoint still reports matched build `9205ff2`.
- Monitoring passed the connected-host latency and private-memory controls.
  The installed wheel recorded 108 checks in 30 seconds, 47 ms p95 and
  667,648 bytes incremental peak private commit. CPU exceeded the frozen
  2% ceiling at 4.54% of one core. An earlier connected-host run measured
  3.32%. Keep the threshold and record the offline measurement separately.
- Candidate real-model streaming, physical reconnection and its timing,
  forced deadline, crash, monitor failure, shared admission, actual runtime
  resource use and manual dashboard comparison await the owner-run
  disposable harness. The controlled transition, monitor-failure and
  unconfirmed-termination regressions passed. Existing offline model
  qualification retains the Japanese reference mismatch and the conservative
  context-boundary result. It did not qualify a full 4,096-token input.
- The Registry 15 ms absolute target and recorded small-load misses remain
  open. Explorer query counts and artifact-read controls passed their
  regression checks. No network or firewall setting was changed.

Stop before activation. Review the CPU miss and collect the disconnected
monitor measurement before proceeding with synthetic qualification.
[Owner commands and emergency recovery](llm-laboratory.md#offline-only-candidate-qualification).

### 2026-12-10 — Bounded offline monitor correction

Installed candidate a777872 retained the adapter capacity, serialized probes on
one worker and isolated late replies. Default routes reject readiness early.
Every potentially permitted sample still reads interfaces, resolver addresses
and routes. The compact Laboratory distinguishes model qualification from
readiness. Quantization comes from the prior digest-bound offline probe.

Connected installed-wheel control only, 119 samples in 30.045 seconds after
30 seconds at rest, 0.209% of one logical core, 94,208 bytes incremental
sampled peak private commit and 1.852 ms p95. Build identity matched, schema
5, native generation disabled, HTTP 409 on connected verification. 19 focused
Python tests and three Chromium tests passed. Build, Ruff and offline dependency
checks passed. The previous 4.54% failure remains recorded above.

[Disconnected measurement and recovery](llm-laboratory.md#offline-only-candidate-qualification)
are pending. Stop if the full offline path exceeds any frozen threshold.
Real-model lifecycle, physical transition, consolidated regression and updated
rollback rehearsal remain gated. No owner refresh.

### 2026-12-10 — Native interface classification correction

Candidate 8397846 correlates the Windows adapter, interface, IP binding, and
route tables by LUID. It retains resolver addresses per adapter and rejects
changes in the link, binding or route inventories bracketing the adapter read.
It distinguishes internal unbound rows from physical, IP-connected, and
routed interfaces. Retained non-default routes on an explicitly down link and
disconnected matching IP family are treated as unusable. SDK 10.0.26100 headers
and live x64 table joins checked the native structure definitions.

The connected installed-wheel control passed in 30.072 seconds. All 119
samples took the early default-route rejection path. CPU was 0.260% of one
logical core, incremental sampled private commit 86,016 bytes, probe p95
1.713 ms, and polling 3.957 per second. Disposable installed API verified
matched build, schema 5, native generation disabled, and HTTP 409 with a
default-route reason. The prior no-default-route report remains inconclusive
for readiness. Focused Python and Chromium checks passed, including
connected, offline-ready, and inconclusive harness cases. The disconnected
installed-wheel full path, real-model runs, reconnection timing, consolidated
regression and rollback remain gated. No owner refresh.

[Owner-run qualification and recovery](llm-laboratory.md#offline-only-candidate-qualification).

### 2026-12-10 — Qualification launcher correction and remaining cases

Both installed wheels stalled at the qualification wait with the launcher
blocking on its stdin pipe. The launcher now gives its disposable server a
per-run stop file and detached stdin. The failing Studio integration
regression passed with the original 30-second limit. An installed-wheel
follow-up completed the fixture in 1.75 seconds and exited cleanly.
The forced-cleanup regression passed. Focused coverage totaled 39 tests.
No application code or wheel changed.

Disposable rollback 9205ff2 → 8397846 → 9205ff2 preserved schema 5 and
both synthetic datasets. Eleven served files matched installed bytes.
The remaining-only owner procedure rejects a connected host before
generation and carries forward accepted owner evidence. Real-model crash
and durable restart recovery, monitor failure, forced deadline, physical
reconnection timing and final consolidated regression remain pending.
[Owner procedure](llm-laboratory.md#remaining-owner-qualification-after-accepted-evidence).

### 2026-12-10 — Remaining owner qualification evidence review

Build 8397846 passed real-model crash and durable restart recovery,
injected monitor failure, and forced deadline in the owner trial
stage9-remaining-192e369b099044eaae832e942c1f8967. Schema 5 artifact and
prompt hashes verified. All owned jobs exited and no trial listeners
remained. The reconnect case completed naturally at 07:55:11.744 UTC.
The earliest nearby Windows network-profile event was at 07:55:24.435 UTC
and Wi-Fi association began at 07:55:26.542 UTC. These events occurred
after the run and cannot qualify any reconnection timing gate. The
harness now retains its notification trace on failed trials and reports
the rejected predicate. Three focused harness tests passed. Reconnection
under active load remains subject to review. No owner refresh.

### 2026-12-10 — Reconnection startup diagnostics

The prior standalone trial ended during runtime startup after an offline
guard interruption. The observed 297 ms from detection to confirmed exit
does not qualify physical reconnection. The disposable harness now collects
terminal evidence after an empty stream and records bounded lifecycle and
guard diagnostics. It requires one independently observed connected
interface correlated with a connectivity rejection. Connected installed
wheel 8397846 returned HTTP 409 with the expected default-route category.
The production wheel and guard are unchanged. Accepted monitor, inference,
recovery and disposable rollback evidence carry forward. Physical
reconnection and final consolidated regression remain pending.

### 2026-12-10 — Standalone physical observer rehearsal

The prior inference trial proved a 16 ms guard detection-to-exit interval,
saved partial evidence, and cleanup. Physical connectivity returned after
the run, so the physical transition gate remains open.

The standalone read-only observer pins the selected hardware interface GUID,
checks media and both IP families, and brackets the transition with monotonic
samples padded by clock resolution. It runs without inference. Three focused
tests passed. Installed-wheel static controls observed 40 connected hardware
samples, 40 disconnected hardware samples, and refused the virtual adapter.
The connected control recorded zero missed slots, 63 ms interval p95,
3.28 ms query p95, and 80 KiB sampled incremental private commit. This is
observer overhead separate from the frozen production-monitor measurement.
Live transition evidence awaits the owner rehearsal.

### 2026-12-10 — Physical observer rehearsal accepted

The owner rehearsal on hardware interface index 12 captured 491 down samples
and two up samples with the adapter enabled. The adjacent transition samples
bracketed media and IPv4/IPv6 connectivity with a conservative width of
94.25 ms, including 15.625 ms clock resolution at each end. The single missed
slot occurred before the bracket. Query p95 was 2.605 ms, CPU use 3.231% of
one logical core, and additional sampled private commit 116 KiB in the
standalone observer process.

The reconnect-only harness now arms the independent observer before
reserving generation and gives it the first-fragment cue. A guard stop
before verified physical connectivity yields an inconclusive result.
The existing installed wheel and six-case workload carry forward.
Final physical timing, consolidated regression and rollback review await
the owner result. [Reconnection-only trial](llm-laboratory.md#reconnection-only-owner-trial).

## Stage 9 stopping checkpoint

2026-12-10 · Owner-directed stop. Preserve wheel source `8397846`, disposable
server correction `d910c9b`, diagnostics and workload `af540de`, `1626592`,
`582a841`, observer `4ff5b3c` and integration `247ffab`. Preserve all earlier
passes, failures and inconclusive trials in place. No refresh, release or
new trial. Native online isolation remains unqualified at `b519999`.

Final local evidence under `.cache/stage9-physical-inference-cb64539c5cce4216bcde9519a44229b2`
contains only results.json. Owner observed one IPv4 and two IPv6 default routes
on interface 12. The guard rejected default routing before workspace creation,
server startup, observer arming or generation. No owned trees remained, no
trial process or dedicated listener on 11439 was found. No timing was measured.

Carry forward connected rejection and 118/118 full offline samples (30.233 s,
1.292% core, 10.879 ms p95, 1,814,528 bytes incremental peak commit, 3.903 Hz).
Real Qwen streaming, saved output, owner-observed comparison, bidirectional
admission, cancellation, crash and reservation recovery, monitor failure and
forced deadline retain their demonstrated scope. Preserve the Japanese mismatch
and conservative context bound. The independent rehearsal bracket was 94.25 ms.
A different interrupted run preserved partial output and confirmed exit in
16 ms after detection, without independent proof of connectivity in time.

Resume only after separate owner review. Require full offline readiness and
one same-run independent physical transition bracket after first streamed text
during active synthetic generation, verified up before guard detection, matching
guard evidence, network_interrupted, nonempty persisted partial output, confirmed
tree exit, reservation release and listener cleanup. Conservative upper bounds
including clock uncertainty must satisfy detection ≤1 s, detection to exit ≤3 s
and total ≤4 s. Early completion or preemptive shutdown is inconclusive.
Monitoring cannot guarantee isolation on reconnection. No confidential workloads.

Only after that pass, complete consolidated regression and verify installed
identity and applicability of the prior schema 5 rollback rehearsal
(`9205ff2 → 8397846 → 9205ff2`). Rehearse again if affected. Separate owner
approval remains mandatory before activation. [Open gates](ISSUES.md#stage-9-stopping-decision).

## Stage 10 Packages A and B — 2026-12-13

Workspace Intelligence adds deterministic questions, locally indexed keyword
search and revision-bound source inspection. The QA route and contextual
links remain available. The candidate is `4881089`. Python passed 263 tests
with one upstream TestClient deprecation warning. The final Chromium
qualification passed all 95 tests. The installed wheel passed the local
API, index, asset integrity and disposable rollback rehearsal.

The Registry's existing 15 ms target remains open. Search above the approved
100,000-document stress fixture reached the indexing cutoff at roughly
191,000 documents. All 31 issue records and schema 5 are retained. The owner
dashboard awaits explicit review. The separate Stage 9 generation gates
remain closed. [Qualification results](intelligence-qualification.md#candidate-results--2026-12-13)
and [API and storage contract](api.md#workspace-intelligence).

## Stage 10 C1 research closure

The owner accepted `f6bcc7f` and `ff0069c` within their demonstrated scope.
FP32 is the reference at .732 nDCG@10, .750 Recall@10 and three of five
complete sets at rank 10. The hybrid tied FP32 exactly and failed its
added-value gate. INT8 remains experimental. Embedding filesystem
isolation, native egress and shared admission remain open.
The AI-assisted owner-approved judgments and frozen results are intact.
See the [evidence inventory](c1/accepted-evidence-inventory.json),
[issue register](ISSUES.md#stage-10-owner-activation) and
[read-only C2 proposal](c1/c2-plan.md). No production code was changed.

## Stage 10 C2 internal retrieval checkpoint — 2026-12-13

The pre-edit freeze is `8bd01e5`, the implementation is `8394cbe`, and
the qualified disposable wheel is `3344fa9`. C2 adds an exact FP32 SQLite
sidecar with resumable checkpoints, stable citations and a bounded,
verified one-hop relationship pilot. The primary 10,000-run FP32 replay
passed its measured latency, update and resource gates. The 100,000-document
stress scan and staging completed within the storage ceiling with slower
retrieval and update times. The Python and Chromium suites, focused final
regressions and disposable rollback are documented in the
[qualification report](c1/c2-results.md). All 35 issue records are retained.

The owner accepted this internal infrastructure scope at `3344fa9` and
`dc31507`. The verified wheel, its rollback receipt and measurements are
retained under `.cache/c2/`. Cold sessions used a loaded encoder and
uncontrolled OS caches. The 100-change primary workload encoded only four
new vectors. The pre-response-ID stress replay does not establish interactive
performance, and the controlled relationship fixtures do not establish
independently reviewed ranking quality. The C1 hybrid gate remains failed.

Port 8010 remains at `0101612`. Stage 9 and production semantic retrieval
remain gated. [Internal contracts](c1/c2-contract.md) ·
[C3 plan](c1/c3-plan.md)

## Stage 10 C3 internal qualification — 2026-12-13

C3 adds typed read-only orchestration, revision-bound evidence packets,
bounded extractive context and optional trace replay. The final disposable
wheel is `0edfb7e`. Installed rollback to `0101612` passed. The primary
orchestration control passed at 45.24 ms p95. Development FP32 reached
four of four complete role sets at rank 5 with all retained during packing.
The lexical default reached one of four. Held-out judgments and scoring
await owner approval. [Qualification results](c1/c3-results.md) ·
[Blind owner worksheet](c1/c3-owner-review.md)

Owner dashboard build `0101612` and schema 5 remain in place. Production
semantic execution, Stage 9 generation and later stages remain gated.

### C3 held-out judgment review

The owner accepted the development scope and submitted 24 AI-assisted
judgments. All 96 grades and eight role references passed the existing
validator. The final comparison remains open because the frozen evaluator
cannot score claim-level sufficiency independently of role retrieval
and omits authoritative and ambiguity evidence from ranked metrics.
The held-out run receipt remains unused.
[Contract conflicts and recommendation](c1/c3-heldout-review.md)

### C3 final locked comparison

Evaluator amendment `9d95f13` passed 18 focused development tests
before the single held-out comparison. FP32 reached four of four
independent evidence sets by rank 5 and lexical expansion reached one.
All modes passed the measured refusal, citation and context-budget
checks. None supplied the three required scientific explanations.
The bounded retrieval results are ready for review. The claim-level
explanation and production activation gates remain open.
[Final locked qualification](c1/c3-heldout-results.md)

### C3 focused scientific explanation correction

`6903504` separates validated scientific explanations from unsupported
conclusions and refusal. The final 43 focused tests and disposable installed
wheel passed. Orchestration measured 39.03 ms p95 on the accepted control.
The historical held-out result remains unchanged. Independent explanation
qualification and production activation remain open.
[Scientific correction report](c1/c3-scientific-explanations.md)

### C3 accepted closure and C4 decision

The owner accepted `6903504` and `1beec3e`. The 43 focused tests verify
separate evidence-bound observations, negative explanations and
refusals. Orchestration measured 39.03 ms p95 on the accepted control.
Scientific-path p95 remains unmeasured. The preserved locked run
contains 0/3 explanations, 1/4 complete lexical sets at rank 5, and
42.19% irrelevant FP32 excerpt tokens across 20 excerpt-bearing packets
per FP32 mode. Independent explanation qualification stays open.
The C1 hybrid benefit gate remains failed. Registry 15 ms remains open.

The 38 C1 inventory hashes, three retained C2/C3 wheel hashes and
single C3 held-out receipt were verified. All 35 issue records remain.
The read-only host assessment found no provisioned qualified embedding
worker boundary. Recommend C4 option C for owner review. The owner
dashboard remains at `0101612`, schema 5.
[C4 decision](c1/c4-integration-decision.md)

### C4 model-free release candidate

Local commits `1b5a5f9` and `9552d0f` freeze and implement the
integration. Matched installed wheel `6bf8b12` adds the versioned evidence
packet, citation revalidation, claim-level support and explicit local trace
export to Workspace Intelligence. The disposable rollback preserved two
synthetic datasets on schema 5. The owner dashboard remains at `0101612`.
The historical explanation gate, Registry 15 ms target and semantic
activation prerequisites remain open. Stage 9 generation stays disabled.
[C4 verification and limitations](c1/c4-results.md)

### C4 owner activation

On 2026-12-14 the managed owner dashboard on port 8010 switched from
`0101612` to matched wheel `6bf8b12`. All 10 table fingerprints, dataset
identities and 15 payload hashes matched through the refresh and live smoke
checks. Schema 5, all 35 issue records and the frozen Git references were
preserved. The owner carries forward the independent explanation, lexical
completeness, FP32 context, hybrid, INT8, Registry and containment findings.
Production semantic execution and Laboratory generation remain gated.
Stage 10D awaits owner review.
[Activation and rollback](owner-review.md#stage-10-c4-owner-activation)

## 2026-12-15 — STAB-01A scientific intent routing

AUD-002 scope started from `40faf60c3f5abb05d914eeb00a352701cf4e45c8`.
The qualified C4 wheel SHA-256 is
`e570be47a5d69be0f67fb79b2cf3094dce6d14de163f06885a42c6a997fd6ddb`.
The initial regression harness selected a search input by the wrong role.
After fixing its selector and before production edits, the Wine fixture
reproduced the legacy answer with pairwise deltas and a missing pooled-score
refusal. The transcript and browser snapshot are in the ignored
`.cache/stab-01a-routing-red*` files.

The frontend resolves an allowlisted scientific operation and exact ordered
scope before choosing an answer path. It retains the original question in the
interface and sends the existing canonical operation to the packet. The
regression observed one packet and zero legacy comparison requests for typed
pooling. Genuine comparisons and contextual links retained their journeys.
The packet reason contract and schema 5 were preserved.

Focused Python verification passed 39 tests with the existing Starlette
warning. The final disposable installed Chromium run passed all 18 selected
checks with no skips. An earlier frontend run had 11 passes and one harness
failure caused by closing an already expanded scientific control panel. The
final run verified the controls after the harness correction. Prettier, Ruff
lint, TypeScript and the Vite build passed. Ruff formatting flagged
`tests/test_api_contracts.py` at the same assertion in the archived starting
tree. That result initially blocked the local commit. The owner subsequently
accepted the failure as a temporary baseline exception for STAB-01A only.
Resolve the separate formatting issue before STAB-11.

The wheel built from the sdist and qualified on a disposable local listener
has SHA-256 `55ed98cb127e5e5c94ed8f41469badc0a8c4b7f6767826ce37039f995d4c74e4`.
The development manifest identifies the reviewed dirty snapshot. The packaged
Python and SQL bytes match qualified C4, all 13 served assets match the
installed package, schema is 5, and direct semantic and generation packet
requests were refused. The build, overview and Intelligence capabilities were
the only three startup API calls on the Ask route for both versions.

The matched 10,000-run A/B/B/A control used 40 measured samples per leg after
five warmups. Orchestration overhead p95 was 9.22 and 8.89 ms on C4 versus
10.03 and 8.74 ms on the candidate, below 50 ms. Scientific packet HTTP p95
was 11.82 and 11.85 ms on C4 versus 12.67 and 11.98 ms on the candidate.
Startup gzip was 116,984 versus 116,985 bytes, below 120 KiB. These are
same-host in-process control measurements. OS-cold and owner-service latency
were not measured. Raw results and build logs are in the ignored
`.cache/stab-01a-*` directories.

The STAB-01A commit records the reviewed application and test content and
generated bundle of the qualified snapshot, with final review documentation.
The existing wheel predates the commit and still identifies its source as a
dirty snapshot based on the starting revision. A new wheel built from clean
committed source and its applicable installed qualification are required before
owner activation. Live owner acceptance is pending. AUD-003, AUD-004 and
AUD-007 remain open.

If rollback is required, review the inverse of the STAB-01A commit on a clean
checkout of the development branch. Apply it with `git revert --no-commit`,
inspect the staged diff and run the applicable checks before creating the
revert commit. A source revert leaves the installed owner runtime in place.

## STAB-01B scientific evidence classification

AUD-003 was reproduced before production edits using the clean
`e2d484c6797cf0849ff34db945a21810de1c544a` source wheel
`b3fce2a23b7109969a3729c0a99cf5fdd94896787996d2cf408f118262c7574e`.
The temporary Wine pair returned a supported compatibility observation and an
abstaining pooled-score refusal, with the structured route and reason both
`incompatible`. The full response and failing regression are retained under
`.cache/stab-01b/red-run` and `.cache/stab-01b/red.log`.

The scientific producer now returns `unavailable` for that verified-compatible
pooling refusal. Both claims, the packet's `abstain` decision, citation token
and ordered source link are preserved. A verified protocol conflict over
otherwise comparable rows retains `incompatible`. Missing, invalid, stale,
unauthorized and unsupported requests retain their existing safeguards.
Equivalent evidence produced the same citations before and after the change.
OpenAPI was identical, and SDK, legacy comparison and all frontend assets
retained their existing bytes. Context packing preserved both claim decisions.
The historical trace was preserved. Replay passed on each matching build and
rejected the prior receipt on the candidate. A probe using a copy with only
the build identity rebound also rejected the obsolete packet identity.

The offline disposable candidate wheel from the sdist has SHA-256
`28154515881050548418c60a40463272f2bcb5cb6a5d8b8261bb3db569d34f4c`.
Its manifest records a dirty development snapshot at the starting commit.
Both wheels matched their installed manifests, schema 5 and all 13 served
static asset hashes. The Ask route made the same three startup API requests.
Direct semantic and generation requests remained refused.

The final installed candidate passed 63 focused Python tests and 18 Chromium
checks with no skips. The baseline passed 61 unchanged-behavior Python
checks with two remediation-specific tests deselected. Typed pooling still
sent one deterministic packet and zero legacy comparison requests. An early
context-packing test used a service different from the app index's service.
The harness was corrected to use the app-owned service. An initial benchmark
attempt seeded before migrations, and a trace probe initially matched both
pytest's physical folder and its current-folder alias. Those attempts are
separate from the final results. Ruff lint and scoped formatting passed.
Repository-wide Ruff formatting retains the accepted unrelated failure in
`tests/test_api_contracts.py`.

The matched 10,000-run in-process control used 40 measurements per lane after
five warmups in each A/B/B/A leg on Windows, Python 3.12.10, AC power and
Balanced mode. Orchestration overhead p95 was 9.25/14.99 ms on the baseline
and 12.54/16.65 ms on the candidate, within the 50 ms gate. Compatible
pooling HTTP p95 was 15.52/17.63 ms on the baseline versus the higher
18.55/19.78 ms on the candidate. Host variability and causal attribution
remain unresolved. Each instrumented pooling request had 32 SELECTs and
12 artifact reads on all four legs. Repeated evidence access is a STAB-09
investigation that requires separate authorization. Startup gzip remained
116,985 bytes, below 120 KiB. The raw samples are retained in
`.cache/stab-01b/{A1-retry,B1,B2,A2}/results.json`. OS-cold and owner-service
latency were outside the measured scope.

The owner accepted the demonstrated disposable scope and authorized a local
commit. The reviewed wheel predates that commit. Its scientific producer bytes
match the committed source, and its build manifest still identifies the
uncommitted snapshot. Live owner acceptance and applicable installed
qualification of a new clean committed-source wheel remain pending.
AUD-004 and AUD-007 remain open.

For source rollback, apply the inverse with `git revert --no-commit` on a
clean development checkout. Review and test the staged diff before committing
the revert. Any installed owner runtime stays in place during a source revert.

## Batch B1 Intelligence stabilization

The batch started at `4eef619` and used the existing packet fields to page
authorized exact-name choices. Tests covered zero, one, two and multiple
authorized matches, including a 1,501-match fixture. The disposable browser
also exercised mobile keyboard paging. The derived lexical index includes
allowlisted aliases from recorded model metadata while source citations
retain their original identity. Completed and failed SGD searches, index
refresh, existing lexical fixtures and citation reopening passed. Scientific
citations present the ordered constituent IDs after one verified reopen.
Per-run revisions are outside the fields available in that response.

The initial clean batch wheel passed 69 selected Python tests and 18
installed Chromium checks. Both theme checks and the narrow-window
scientific citation check passed. The final pagination polish removes the
ordinary search pager from exact-name clarification pages. Raw failing
regressions and qualification results are in `.cache/b1/`.

The matched A/B/B/A control recorded 40 observations after five warmups per
leg. Lexical orchestration p95 was 9.28/10.07 ms baseline and 12.60/9.44 ms
candidate against the 50 ms ceiling. Exact-name clarification p95 rose from
10.02/9.74 ms for two choices to 14.69/13.36 ms for ten choices. Pooling
still measured 32 SELECTs and 12 artifact reads, retained in the STAB-09
backlog. OpenAPI and the three Ask startup requests matched. Owner-service
latency and corpus-wide ranking remain outside this run.

## Essential launcher stabilization

STAB-02 adds explicit stale-record recovery and records runtime and launch
environment identity for verified rollback. Recovery requires an absent PID
and listener, three workspace locks, an exclusive loopback bind and a stable
launch record. Launcher health and asset checks use direct local requests and
reject redirects. Read-only integrity snapshots now close their SQLite handles.

The disposable rehearsal reused a verified installed C4 wheel and ran the
current launcher against an isolated workspace and an ephemeral port. It
verified startup, rollback after an injected candidate validation failure,
rollback environment, successful refresh, recovery after abrupt process exit,
restart and clean shutdown. Schema 5 and the four launcher table fingerprints
matched. Laboratory discovery remained disabled. The first rehearsal reached
its functional assertions but failed cleanup because a SQLite handle remained
open. The final rehearsal completed cleanup. Raw output and the pre-fix
regressions are in `.cache/essential/`.

The targeted security review covered loopback authority and browser request
guards, artifact path and digest verification, Studio admission and Windows
worker limits, bounded numeric model loading, and prompt and citation evidence
boundaries. Installed dependency metadata was consistent. Adversarial dataset
coverage and dependency advisory status were not independently established.
Passes on these fixtures do not qualify isolation from arbitrary local code.

STAB-03–08 presentation and refresh work remains deferred. Existing Studio
contract holdbacks and historical evidence are preserved. Stage 10D moves to
offline evaluation preparation. The independent AUD-010 run and AUD-009
filesystem, egress, recovery and admission gates remain open. Stage 9 physical
reconnection and native online isolation remain gated. Live owner launcher
acceptance and any capability activation require separate approval.

## 2026-12-17 — Repository engineering review skill

The root contributor instructions now route significant changes through
`mlw-engineering-review`. The skill adds checkpoint self-review, weighted
assessment with coverage, and readiness reporting while retaining the existing
contribution and stabilization policies. The bundled validator accepted the
skill. A fresh Codex CLI 0.165.0 app-server session listed the exact checkout
skill as enabled with repository scope. Discovery evidence is in
`.cache/engineering-skill/discovery.log`. Discovery does not establish how a
future model will apply the policy. A reviewed revert of the configuration
commit can remove the setup. Stage 10D remains outside this checkpoint.

## Stage 10D model-free development capture

The capture helper exercises the unchanged packet and evidence APIs and uses
the C3 citation audit. It accepts no execution mode beyond the public model-free
request contract and emits no independent score. The development tests cover
lexical order, scientific refusal, authorized reopening, expected reopen failure,
authorization rejection and conflicting payloads for one citation. A failing
regression reproduced silent duplicate collapse during self-review. Capture
now rejects conflicting payloads before the audit deduplicates citations.

Self-review scored 8.33/10 initially and 9.00/10 after the correction, with
90/95 applicable weight assessed. Functional correctness (8→9), security
(7→9) and testing (8→9) reflect the reproduced conflict and rejection test.
Scientific integrity, recovery, maintainability, compatibility and documentation
each scored 9, based on unchanged claim and API contracts, failure-path tests,
reuse of the scorer and the reviewer handoff. This applies only to development
capture. Performance was unmeasured and UX was inapplicable. Independent
scientific and installed-candidate qualification remain pending.

See the [reviewer handoff and runtime prerequisites](c1/stage10d-qualification.md).
The next step is reviewer-controlled fixture and judgment freeze with owner
approval before installed scoring. Evidence is in `.cache/stage10d/`. A reviewed
revert of the capture and handoff commit removes this development tooling.

## Stage 11A isolated planning foundation

The approved preview validates JSONL and LoRA settings locally, binds raw and
canonical identities to the split receipt, and displays fixture-based counts
and simulated loss. It is available only through the isolated development
entry with explicit fixture selection. See the [architecture and preview
instructions](stage11-architecture.md#approved-11a-scope).

Five focused checks passed, including narrow Chromium keyboard operation,
step-by-step chart values, configuration errors and an automated axe scan.
Preview and production TypeScript checks and scoped Prettier passed. The
disposable production build matched all 13 released dashboard files. Existing
Studio and Registry compatibility was checked at the shipped bundle boundary.
Training-backed or inference-backed suites were outside the authorized scope.

Initial self-review scored 8.29/10 and revised self-review scored 9.00/10
with 85/90 applicable weight assessed. Functional correctness (8→9) reflects
the scaling underflow fix, scientific integrity (7→9) the source snapshot fix,
and testing (8→9) the failing regressions that now guard both. Security,
maintainability, compatibility, UX and documentation each scored 9 based on
strict parser cases, reuse of the chart, bundle identity, keyboard and axe
checks and the reproducible fixture workflow. Performance was unmeasured.
Runtime recovery was inapplicable. Evidence is in `.cache/stage11a/`.
The preview is ready for development review only. Stage 11B and 11C retain
their execution and approval gates. A reviewed revert of the preview commit
removes the tooling without an application or workspace rollback.

## Stage 11B fixture-only checkpoint

The approved amendment was committed before implementation. The checkpoint
adds a test-only Python oracle and frozen vectors exercised against unchanged
Stage 11A TypeScript. It binds raw bytes, normalized records, partition
membership and source-bound receipts, including NFC, UTF-16 ID ordering and
transitive groups. The fixture contracts cover pinned configurations and
adapter aliases, expected tensor shapes and contiguous byte ranges, mocked
ownership and shutdown, measured-or-unavailable observations, and paired
held-out response-token loss. The synthetic byte ranges are metadata fixtures
and supply no evidence about actual Safetensors parsing or loading.

Self-review was initially 8.11/10 and revised to 9.00/10 on the fixture
scope, with 90/95 applicable weight assessed. Functional correctness (8→9),
security (7→9), recovery (7→9) and testing (8→9) reflect the failing regression
for truthy non-boolean exit evidence, strict rejection, and new silent-worker
expiry and concurrent cancellation/publication checks. Scientific integrity,
maintainability, compatibility and reproducibility each scored 9 based on
cross-language digests, exact paired target accounting, isolated modules,
unchanged production paths, and replayable test evidence. Performance was
unmeasured and UX inapplicable to this addition. The score describes contract
behavior under synthetic inputs and is neither independent scientific
verification nor runtime security evidence.

Forty-two fixture checks and five Stage 11A browser checks passed. The Node
golden-vector verifier and scoped Ruff passed. Production source, frontend,
the dependency lock, schema and frozen refs matched the baseline. Evidence
and the preserved failing test output are in `.cache/stage11b-fixture/`.
Next, separately approve an OS isolation and CPU-profile qualification plan
under the existing Stage 9 and 10 gates. No worker or independent evaluation
data was accessed. A reviewed revert of the fixture commit removes these
contracts without changing an installed application or workspace.

## Stage 11B owner acceptance and shared runtime assessment

The owner accepted fixture-only commit
`6bd4aa655d6372a7b1905f3ce67963887438fbc7` within its demonstrated scope.
No execution, containment or production capability was qualified. The
[shared runtime plan](shared-runtime-qualification.md) records the read-only
host inventory, adverse evidence, approval boundaries and the next inert
qualification checkpoint. S9-001, S9-002 and AUD-009 remain open.

## 2026-12-17 — Laptop runtime feasibility

Accepted a76ea22. [Laptop assessment](shared-runtime-qualification.md)
prioritizes an inert native LPAC trial pending approval. Fixture-only
70a5b61 corrected operation identity and timeout recovery, 49 tests passed.
All runtime gates remain open. No guest or model started.

## 2026-12-17 — Disposable native LPAC experiment

[Trial and limitations](lpac-inert-trial.md) at harness 73daee3. Synthetic
file denials and Job teardown observed. Winsock initialization failed, leaving
egress unqualified. No runtime, admission integration or activation approved.

## 2026-12-17 — R1–R4 native follow-up

[Results](native-followup.md) retain the accepted first experiment. Scoped
admission tests passed. Winsock, CPython and resource gates block CPU LoRA.
No production, schema, release or capability changes.

## 2026-12-17 — Final native runtime decision

[Decision and evidence](final-native-runtime.md) defer LPAC for Python.
Sustained CPU passed, aggregate peak and Python failed. Experimental
admission now detects ledger-only rollback and verifies reopened process
identity. The proposed inert Docker Linux trial requires separate approval.
Standard LoRA and production activation remain blocked.

## Runtime freeze and functional resumption

[Closure and work queue](runtime-freeze.md) retain the rejected Docker
preflight and freeze runtime qualification. Synthetic container admission
at 34d6464 passed its scoped checks. Stage 10D reviewer preparation and
S8-001 classification comparison are independent of runtime activation.

## S8-001 — bounded classification comparison

Owner accepted the freeze through e8f54ad. Implementation b9b6f48 adapts
decision-tree v1 binary records to [existing comparison routes](api.md#s8-001-recorded-studio-decision-tree-comparison).
The disposable fixture setup first needed schema initialization. The
corrected pre-edit baseline failed three cases including missing manifest
and skipped corrupt evidence. The six ordered validation rows gave left
2/6 and right 4/6 accuracy, 1/4 and 2/3 macro-F1, one both correct, one
both incorrect, one left-only and three right-only. Disagreements occurred
at zero-based rows 12, 14, 19 and 21. Swapping reversed the deltas and
one-sided counts. No independent judgments were used.

38 boundary tests plus one tracking-only regression passed. One Starlette
deprecation warning. Scoped Ruff and staged diff checks passed. Evidence in
.cache/s8001 includes baseline, review-red, boundary and legacy logs.
Self-review found impossible metric-only accuracy, added feasible binary
support checks for both metrics and verified one snapshot and two evaluation
reads. Correctness 7→9, science 6→9, testing 7→9, documentation 7→9.
Security, recovery and architecture each 8→8 due to metadata-only model
binding, synthetic failure coverage and recipe-specific adaptation.
API compatibility 9→9. Weighted self-review 7.33→8.61/10, 90/95 applicable
weight. Latency unmeasured. UI outside scope. The remaining classification
work starts with canonical multiclass integer labels and per-class fixtures.
Arbitrary string labels need API review. Installed workflows, additional
recipes, reruns, Playground and explanations retain separate qualification.
Revert the documentation and implementation commits in reverse order.

## S8-001 classification comparison and dashboard handoff

Accepted b9b6f48 and ba01c79. Backend 95e83bc and dashboard 7a337c1 extend
recorded Studio comparison to three revision 1 recipes and exact integer
and string classes. The opt-in label map preserves default response shapes.
Multiclass fixtures cover canonical negative and multi-digit values, the
distinct strings 01 and 1, Unicode, history validation and metric-only
availability. See the [API contract](api.md#s8-001-recorded-studio-classification-comparison).

Two new cases failed on the pre-edit baseline. The recorded results in
.cache/s8001-batch cover 41 Python tests and one Chromium test against a
disposable offline-built wheel. The browser used a 375 px viewport,
keyboard activation, Back, exact run IDs and original string labels.
Wheel SHA-256 is
616ad6a1fe2462927542e563dd7a21b68642213d39c16a7abd878614ee8d4d61.
Scoped Ruff, TypeScript, Vite and staged whitespace checks passed.
No live installation, model training, independent evaluation, or latency
measurement was part of the batch.

Self-review 7.11→8.47/10 at 95/100 coverage. Function 6→9 and science
7→8 reflect the new label identity and metric checks, with incomplete
multiclass macro-F1 reconciliation for absent rows. Security 8→8 and
recovery 8→8 reflect claim and digest checks with disposable evidence
and no interrupted live workload. Tests 7→9, compatibility 8→9,
UX 5→9 and docs 7→9 reflect the installed fixture and recorded contract.
Maintainability stayed 8 due to the Studio-specific adapter and
compatibility handling. Performance unmeasured.

Roadmap review leaves verified reruns, Playground and explanations as
separate S8-001 execution and analysis slices. The next original
model-free milestone is the independent Stage 10D reviewer freeze and
installed scoring, which needs reviewer-authored judgments. The student
classification installation and participant pilot remain open. Runtime
freeze and activation gates continue. Historical optimization and the
Evolution redesign remain deferred.

## Consolidated stabilization Batch 1

[Audit crosswalk](stabilization-batch1-crosswalk.md) records all 83 source IDs
with original severity and scoped dispositions. Baseline 2856cb7. Evidence
and exact failed and passing outputs are under .cache/stab-batch1.

* 4959b11 uses Studio registration metadata, selects the latest stored
  ERROR through the existing Run Detail identity query, and returns raw
  left/right Studio comparison differences. No extra list queries, blob
  reads or migrations. Failed detail adds one indexed subquery within the
  existing statement. The compact artifact reference allowlist adds three
  names. The prior detail fixture reproduced a missing failure_log.
* fb82fc5 moves the existing job observer to the shell. A terminal job
  refreshes the authoritative overview and view revision once for that
  observed job, even after navigation. No speculative counts. No additional
  observer polling interval. It also distinguishes unknown comparison
  equality, presents recorded configuration and failure context, labels
  held-out counts, renders consistent local and exact UTC timestamps, and
  makes nearby analysis destinations reflect recorded artifacts.
  The baseline installed browser run failed all four new cases run there.
  The shell observer and invalid timestamp fallback address self-review
  concerns about route changes and historical log records.

Scope passes for UX-015, UX-016 and UX-020. UX-036 passes the observed
terminal paths on a disposable candidate. Live owner, restart-mid-job,
concurrent reads and broader affected-route qualification remain open.
UX-004/008/017/019/021/024 have scoped improvements. Broader analysis
capabilities, complete configuration availability, future lifecycle
instrumentation and human evaluation retain their existing gates.

Installed disposable wheel SHA-256
c0d657de01a0f56fd10f33574c144bd0b06fc3e8c9d2687e93b5539ba3bfdd7a.
Offline sdist and wheel, scoped Ruff and Prettier, TypeScript and Vite,
57 packaged Python, six installed Chromium, identical 13 static files,
fresh schema 5, and staged whitespace checks passed. Starlette emitted
its existing TestClient warning. The browser fixtures observed one new
overview request each for completed, failed and cancelled after navigation,
and two job reads per scenario. Existing discovery and compact detail
checks passed. The Vite gzip entry grew from 117.69 to 118.90 kB and
stayed under 120 kB. No matched latency or host-resource benchmark.

Self-review weighted 6.79 to 8.58 out of 10 over 95/100 assessed weight.
Function 6 to 9 for completed, failed and cancelled paths. Science 6 to 8
for evidence and held-out labels, with partial configuration gaps.
Security 8 to 9 for recorded-only diagnostics and preserved artifact and
execution boundaries. Recovery 6 to 8 for navigation and terminal
deduplication with restart gaps. Tests 7 to 9 for failed baselines and
installed regressions. Maintainability 8 to 8 due to existing shared
paths with separate evidence contracts. Compatibility 8 to 9 for schema,
packaged assets and an optional API field. UX 6 to 8 for reachable links,
with no human session. Documentation 7 to 9 for crosswalk and reproduction
evidence. Performance score unmeasured beyond size and request counts.

Revert checkpoint documentation, dashboard, then backend to roll back.
Frozen local refs remain at e2efaf9bbd23c7a683b477784b4d9ceada81c1b0.
Next bounded stabilization scope is STAB-05 navigation/findability, with
STAB-11 and owner acceptance separate. Runtime and independent evidence
gates remain open. No subsequent package started.

## Consolidated stabilization Batch 2

Accepted Batch 1 at cc083ad. 14f1721 updates STAB-05. The installed baseline
reproduced both the missing page destinations and a keyboard-focused
link outside the fixed sidebar viewport. The sidebar now scrolls and
places the selected-run disclosure below primary links. One route table
supplies sidebar and palette metadata. Normalized exact page matches rank
first, separated from bounded workspace records. A review regression
showed that an earlier record arriving asynchronously could steal the
active position. Selection now follows the destination across responses.
Connected links retain run, snapshot and ordered comparison identities.
The Laboratory describes discovery, runtime access, qualification,
offline verification and admission separately from the execution control.
The existing runtime restrictions remain enforced.

Updated the [crosswalk](stabilization-batch1-crosswalk.md) for affected
IDs only. UX-038 is verified within the disposable installed fixture.
S7-009, S7-025, UX-017 and UX-037 remain partial. Existing status-filter
links already address the scoped UX-006 proposal. UX-014 is the deferred
calibration explanation in the original register. Human accessibility,
owner installation and runtime qualification remain open. Chromium CSS
zoom at 200 percent is covered. Native browser zoom and other browsers
remain unmeasured.

Local evidence at .cache/stab-batch2 includes two baseline failures and
the reproduced late-result failure. Final offline sdist and wheel passed
39 Python and 15 installed Chromium tests. Browser checks covered the
nine palette destinations, narrow dark and short layouts, Escape, Back,
missing records, exact routing, readiness and all three Batch 1 terminal
refresh cases. Light and dark Laboratory inspector checks used model-free
input. One existing Starlette warning and existing Node warnings appeared.
Scoped Prettier, TypeScript, Vite and staged whitespace checks passed.
All 13 static files matched the installed candidate and fresh schema was 5.
Wheel SHA-256 b79bc44b78db01491a343270000d1cd2a438e7b705911ea317b25f62eb0bcca3.
The wheel captures the tested development content before its local commit.

Entry gzip 118.90 to 119.09 kB against 120 kB. Entry CSS 16.36 to 16.38 kB.
Existing on-demand Help chunk 11.73 to 12.10 kB. Palette opening preserved
three bounded local queries with limit four and added no startup fetches.
Latency and host utilization were unmeasured.

Weighted self-review 6.95 to 8.95/10 over 95/100 applicable weight. Function
6 to 9 for page routing and stable selection. Science 8 to 9 for exact
context and maintained capability restrictions. Security 8 to 9 for local
bounded results and readiness refusal. Recovery 6 to 9 for Back, focus
restoration and late responses. Tests 7 to 9 for negative and installed
cases. Architecture 7 to 9 for shared metadata. Compatibility 8 to 9 for
retained hashes, schema and package checks. UX 6 to 8 with no human session.
Documentation 6 to 9 for the corrected issue mapping and workflow guidance.
The performance score is unmeasured beyond structure and transferred sizes.

Rollback by reviewed local reverts of the checkpoint then 14f1721.
Recommend a narrow STAB-06 batch for record identity, calibrated-confidence
wording and prediction provenance. No Batch 3 or owner activation started.

## Consolidated stabilization Batch 3

Accepted f01b282. e8dd64d changes record identity and evidence presentation.
Selection names identify the model, experiment and full ID. Compare shows
compact timestamps with exact disclosure and copyable IDs. Registry lists
original versus rerun and recorded time using existing metadata. The
Prediction Explorer labels zero-based snapshot positions. Probability
tables and decision paths state the calibration limitation, and pickle
downloads carry an accessible integrity and trust warning. Playground
names its numerical export digest separately from the fitted artifact.

The previous installed candidate failed four focused browser checks.
Review of the decision-path contract found that the view could also show
a response with matching request URL and conflicting payload identity.
The view now requires the requested row index, fitted registration
reference and numerical export digest to agree before rendering observed
class, recorded correctness, computed result or traversal. The installed
synthetic test checks all three mismatches independently. Capability
refusals and model-free validation remain in force. No runtime or producer
contract changed.

5a13ad4 verifies the Registry list remains two SQLite statements with zero
blob opens. Explorer retained the four-query list budget. Final offline
source distribution and wheel passed 37 Python tests and 18 installed
Chromium tests. These include navigation, evidence, artifact integrity
presentation and the three Batch 1 terminal refresh cases. Browser
traversal and Playground metadata came from synthetic responses.
Prettier, scoped Ruff, TypeScript, Vite and staged diff checks passed.
Installed assets matched the 13 checkout assets; fresh schema was 5.
Wheel SHA-256 db15aba0b1e78547f31f87ce48b8f71a0279740ccf4dc9df76bc8cc091769a65.
It captures the tested development content before local commits. Raw
output, prior and final bundles and baseline regressions are under
.cache/stab-batch3. The entry gzip size rose from 119.09 to 119.56 kB
against 120 kB. No latency or host utilization measurement.

Self-review weighted 6.68 to 8.74/10 over 95/100 weight. Correctness 6 to 9
for disambiguated identities and row binding. Science 6 to 9 for recorded
correctness and calibration limits. Security 7 to 9 for digest distinction,
opaque download caution and no additional execution. Recovery 7 to 8 for
stale response suppression with unqualified owner behavior. Testing 6 to 9
for red cases and installed regressions. Architecture 8 to 8 for shared
components and existing contracts. Compatibility 9 to 9 for unchanged API
and schema. UX 6 to 8 with human assistive technology pending.
Documentation 7 to 9 for the updated workflow and audit dispositions.
Performance score unmeasured beyond structural budgets and bundle sizes.

[Audit crosswalk](stabilization-batch1-crosswalk.md) preserves unresolved
items. No arbitrary feature-name mapping or Registry row capability scans.
Owner Decision Path row 25 and human accessibility remain unverified.
Runtime and independent evaluation gates remain separate. For rollback,
review local reverts of the documentation, 5a13ad4 and e8dd64d in reverse
order. The next proposed scope is a bounded STAB-07 pass on Studio draft
and dataset navigation. Stop at Batch 3.

## Consolidated stabilization Batch 4

Accepted Batch 3 at 90191a7. 6c05c7d records the scoped STAB-07 changes.
The baseline lacked bulk controls and showed a default configuration
alongside saved Studio results without a clear draft boundary. Both
installed baseline regressions failed as expected. The successor lists
selected and available header columns independently of the 64 cap,
preserves manual order when extending it, and excludes the target.
At 65 available columns it withholds bulk selection instead of truncating.
Class requirements are stated without inferring counts from a header.
Saved completed, failed and cancelled views preserve the exact run,
diagnostic and recorded recipe where supplied. Missing prediction rows
receive an unavailable state. Review consolidated form eligibility for the
button and submit handler after identifying separate checks.

Exact dataset-version filters now show a snapshot link even when no
runs match, with the recorded dataset name when a matching run supplies
it. Dataset detail avoids one hidden catalog request. Storage typing
remains separate from explicit Studio roles. Experiment metadata stays
within existing recorded ID and run count. Extra group aggregates,
snapshot grouping, raw rows, additional statistics and historical draft
reuse remain separate proposals. See the [affected dispositions](stabilization-batch1-crosswalk.md).

The same Vite build reproduced 119.56 kB gzip at baseline. The pre-feature
reuse experiment measured 119.60 kB and recovered no gzip headroom.
The final build measured 119.93 kB against 120 kB. Reused exact probability
rendering and score formatting, with no chunk moves. Entry CSS and on-demand
Help stayed at 16.38 and 12.10 kB gzip. No latency or host resource
measurement. Installed Chromium observed zero hidden catalog list requests
on the dataset detail path, and Python query and artifact bounds passed.

Offline source distribution and wheel passed 39 Python and 25 installed
Chromium tests, including keyboard bulk controls, 64/65 columns, default
and narrow dark layouts, missing snapshots, two same-name versions, Back,
terminal overview refresh, navigation and provenance conflict regressions.
All 13 static files matched the build and fresh schema was 5. Scoped
Prettier, TypeScript, Vite and staged whitespace checks passed.
Wheel SHA-256 54a0d8cac3af8d090448ce59df006d10212055c665ab3aa1d8b26c2a3049c260.
The wheel captures application content before its local commit. Raw
outputs, baseline failures, intermediate builds and package evidence
are under .cache/stab-batch4.

Weighted self-review 7.00 to 8.68/10 over 95/100 assessed weight.
Correctness 6 to 9 for capped selection and identity. Science 7 to 8 for
authoritative rules and explicit evidence limits. Security 8 to 9 for
preserved boundaries and guarded form submission. Recovery 7 to 8 for
missing evidence handling and navigation. Testing 6 to 9 for baseline
failures and installed regressions. Architecture 8 to 9 for reused
metadata and rendering. Compatibility 9 to 9 for unchanged contracts.
UX 6 to 8 pending human verification. Documentation 7 to 9.
Performance unmeasured beyond bundle and request budgets.

Use reviewed local reverts of documentation then 6c05c7d for rollback.
The recommended Batch 5 scope is a bounded STAB-08 visualization and
accessibility pass starting with a fresh build budget check. Frozen refs,
owner and runtime restrictions remain in place. Work stopped at Batch 4.

## Consolidated stabilization Batch 5

2026-12-18. Accepted Batch 4 at c3639d6. Batch 5 covers a narrow entry
optimization and STAB-08. See the [audit dispositions](stabilization-batch1-crosswalk.md)
and [chart guide](scientific-charts.md).

- 8e5fb41 defers Laboratory code until navigation. The Vite Rollup inventory
  identified Laboratory as the largest first-party module in the entry chunk
  (30,499 rendered characters before final minification). React dominated
  overall. There was no evidence supporting broader route splitting, dependency
  removal or another source-deduplication pass. Direct navigation, Back and
  chunk-download failure were exercised without invoking generation.
- 46a1f76 labels Explorer metrics while retaining raw keys, exposes raw
  comparison deltas on hover, and corrects the stale paired-page display
  (reproduced as 101–6 of 6). Valid one-page bounds and empty filter behavior
  passed before the fix. The recovery control returns to page one and restores
  focus to the disclosure. No ranking, scoring, calibration claim or evidence
  eligibility changed. Probability bars remain optional and deferred.
- The same change uses themed canvas title ink, separated coincident boundary
  markers, concise log-axis notation, exact parsed history values and the
  recorded slider step as accessible value text. Baseline dark title ink
  #666666 on #232425 gave 2.71:1. Candidate #f1f1ed gave 13.73:1; sampled
  light title ink gave 15.41:1. Actual downloaded accuracy PNGs were 294×230
  light and 1013×355 dark. The linked log-loss exports were 272×230 and
  477×355. The axis domain, missing observations, numeric step spacing, linked
  cursor, keyboard navigation, zoom/pan/reset, and downloadable values remain
  intact. Dense coincident series and exhaustive export shapes remain open.
- affcc6e corrected a stale Explorer pagination assertion to require the full
  accessible run selection label while still asserting the exact ID after the
  delayed response. The initial combined run also seeded newer experiments
  ahead of an existing navigation test; ran the data-writing test separately
  against the same installed wheel. Retained the initial failures.

Vite reproduced 119.93 kB gzip. Optimization alone measured 115.94 kB.
The final entry was 115.91 kB, saving 4.02 kB against the 120 kB limit.
CSS stayed at 16.38 kB and Help at 12.10 kB gzip. History increased from
2.55 to 2.70 kB and Figure from 59.90 to 59.92 kB gzip. Cache-disabled
loopback Chromium reported 392,161 → 378,129 bytes transferred for the
entry JS, with the same three startup asset requests and eight API
requests. Laboratory added one script request (14,742 wire bytes,
4.66 kB gzip build size), keeping its two API requests. A user who enters
Laboratory immediately after Explorer transfers 710 more JS wire bytes
across the two views. These loopback responses had no content encoding.
CPU, memory, parse time, user-perceived latency and network variability
were unmeasured.

AUD-005 remains open. Three baseline and three successor dark 1366×768
samples at the same keyboard-selected step showed identical sampled colors.
Track border over card was 4.21:1, border against unfilled track 3.04:1,
thumb against unfilled track 5.42:1 and focus ring against card 7.09:1.
Targeted Axe did not flag the sampled slider label. The native track
interior alone against the card is low contrast. The track boundary and
thumb were visible in these samples. The historical intermittent adverse
result remains unexplained. Headless Chromium and the previous CSS zoom
simulation do not establish native browser zoom, human screen-reader
behavior, broader WCAG conformance or live owner acceptance. S7-021 retains
its separate prior navigation transition evidence.

Offline sdist and wheel from 46a1f76 used an already cached Setuptools
backend and an isolated candidate target with no dependency installation.
Wheel SHA-256 1cdbcfbdb4e3495fd0cf5051ef0926b53b4f10059e57feeb0a94dc9dc326fe07.
The test-only assertion correction followed that wheel. All 14 packaged
and served static files matched, OpenAPI matched Batch 4 and fresh schema
remained 5. Verification passed 41 Python checks and 37 distinct installed
Chromium cases plus three focused dark-slider repetitions. The 200-record
Explorer test used the existing browser clock pattern with synthetic
records. Previous terminal summaries, navigation, provenance refusals,
Studio limits, dataset-version links, SQL and evidence read bounds were
covered. The unrestricted browser/training suite was outside this
checkpoint. Scoped Prettier, TypeScript, Vite and staged diff checks passed.
Raw reports, original exports, baseline and harness failures, transfer
records, wheel and pixel samples are under .cache/stab-batch5.

Weighted engineering self-review went from 7.70 to 8.95 over 100/100
assessed weight within the disposable scope. Correctness 7→9 for exact
readings and stale-page recovery. Science 8→9 for exact presentation and
unchanged denominators and comparison gates. Security 9→9 for the unchanged
API/runtime boundary and withholding Laboratory API calls when its chunk
fails. Reliability 8→9 for keyboard recovery and the reloadable import
failure. Testing 7→9 after correcting stale harness expectations and
preserving failing baselines. Architecture 8→9 using the existing route,
chart and exact data paths. Performance 7→9 for demonstrated transfer and
request counts only. Compatibility 9→9 from package, schema and OpenAPI
checks. UX 6→8 because human and native-zoom checks remain open.
Documentation 7→9 with named evidence, residual limitations and rollback.
Independent verification was outside the scope of this self-review.

For rollback, review local reverts in reverse order, starting with the
checkpoint documentation, then affcc6e, 46a1f76 and 8e5fb41. Recommend a
separately approved, measurement-first STAB-09 batch targeting the
Registry query/latency discrepancy and repeated pooling evidence reads,
using matched disposable fixtures before any optimization. Live owner
acceptance, protected workspace and runtime gates remain outside this
checkpoint. Stop at Batch 5.

## Batch 6 performance investigation paused at the Registry gate

Resumed from 61b1260. The Registry control reused the original
measure_intelligence fixture (10,000 runs, 9,000 registered model
references), 40 warm samples per leg after five warm-ups and nearest-rank
p95. Cold is the first request for the endpoint in the harness, with no
OS cache control. The Batch 5 installed candidate reproduced 44.07 ms p95
against 15 ms. The same local Python 3.12 environment and in-process
TestClient ran an alternating baseline/trial/trial/baseline check.

| Registry leg | First request ms | Median ms | p95 ms | Process CPU s |
| --- | ---: | ---: | ---: | ---: |
| A1 installed baseline | 25.59 | 28.72 | 44.34 | 1.094 |
| B1 disposable SQL trial | 21.96 | 24.34 | 36.71 | 1.031 |
| B2 disposable SQL trial | 25.54 | 26.97 | 39.30 | 1.063 |
| A2 installed baseline | 28.80 | 31.07 | 40.07 | 1.250 |

All legs returned 14,496 response bytes. The outside-paired p95
differences were 7.63 ms (17.2%) and 0.77 ms (1.9%). SQL replay isolated
the Registry count and page selector. The original plan scanned the
artifact index, looked up runs by ID and sorted page candidates using a
temporary B-tree. A run-first scan used the existing covering artifact
index on run ID and name. Replayed count median fell from 9.96 to
4.08 ms, and page SQL from 13.61 to 8.17 ms. The replay represents one
dense registration distribution. An explicit artifact-first join gave
the original plan. The trial changed the unfiltered listing only and
was excluded from production. Neither trial leg met the mandatory gate.
The test did not establish behavior under sparse or mixed distributions
or justify changing schema or adding a persistent cache.

The original 10,000-run Explorer list baseline measured 39.48 ms p95.
This is a single HTTP endpoint measurement. AUD-008 browser critical path,
profile attribution and mixed load remain open. The reused compatible
pooling fixture gave 25.65 ms internal and 34.43 ms HTTP p95 across 40
warm samples. One instrumented packet used 32 SELECTs and 12 artifact
reads totaling 3,508 bytes. Its manifest, split and scientific record
were each read four times across the paired request. The separate
lexical orchestration lane measured 33.02 ms p95 against 50 ms.
No conclusion about broad concurrency, peak commit or browser CPU
follows from these measurements. No production application or asset
changes were retained.

Raw evidence is in .cache/stab-batch6. The initial pooling harness
expected an older managed-build marker and stopped. The retry instead
confirmed all installed package bytes against the existing wheel and
asserted schema 5. Original evidence and both attempts are retained.

Pause Batch 6 for the failed AUD-006 gate. The next decision is whether to
authorize a disposable indexing feasibility study on dense and sparse
controls before proposing any migration. Separately, use the current
pooling baseline to evaluate operation-local reuse with fresh citation
reopening and integrity checks. Batch 7 integrated qualification follows
resolution or an explicit disposition of the Registry gate and the
remaining STAB-09 work.

Installed Batch 5 passed 41 focused comparison, identity and API contract
tests. The disposable Registry trial passed the metadata-only guard,
including two data statements and zero blob opens. No successor wheel
was warranted. Engineering self-review for this investigation moved from
7.35 to 7.76 out of 10 over 85/100 assessed weight. Correctness, scientific
integrity, isolation, maintainability and compatibility each stayed at
8 within the fixture scope. Testing improved 6 to 8 after alternating
the controls and reusing the structural guards. Performance improved
2 to 3 for attributed SQL work with the absolute gate still failing.
Documentation improved 7 to 9 with failed attempts and reproducible
receipts retained. Recovery and human UX were unmeasured. This score
does not constitute implementation or release acceptance.

## Batch 6A Registry feasibility decision · 2026-12-18

AUD-006 remains open. No migration recommended. Base 7285322, unchanged
Batch 5 application wheel. Disposable SQLite 3.49.1, Python 3.12.10,
Windows Balanced, battery observed during study. Same TestClient and
measure_intelligence seed, overview and runs controls before GET /api/v1/models,
default 25 rows. Per distribution A B C C B A with fresh databases,
one first request, five warm-ups and 40 timed calls per leg. Nearest-rank
p95 target 15 ms. First request does not establish cold OS caches.
Dense has 9,000 registrations on 10,000 runs. Sparse retains 40 registrations
with hex IDs ending 01 after seeding. Timings in ms, slash separates legs.

| Plan | Dense first | Dense p50 | Dense p95 | Sparse first | Sparse p50 | Sparse p95 |
| --- | --- | --- | --- | --- | --- | --- |
| A existing | 22.24/48.15 | 23.35/33.92 | 46.75/46.99 | 10.26/8.53 | 8.18/6.57 | 9.94/10.24 |
| B ordered | 16.06/13.84 | 11.98/13.06 | 15.87/18.40 | 9.54/11.12 | 10.69/10.02 | 16.33/12.48 |
| C ordered + ID | 18.69/11.90 | 11.01/11.60 | 16.20/16.42 | 11.62/8.92 | 10.29/8.15 | 17.70/14.95 |

A scans the covering artifact key, looks up runs and sorts candidates.
B walks a completed-only (started_at DESC, id DESC) index and probes
the artifact key for both statements. C also uses a completed-only ID
index for artifact-first counting. B/C restrict join changes to the
unfiltered path. Both leave a last-term sort on name and final page
sort. Metadata joins and the recorded-model lookup stay page-bounded.

Separate correlated instrumentation, 80 warm requests per dense variant.
Each cell is median / p95 ms. Percentiles are not additive.

| Region | A | B | C |
| --- | --- | --- | --- |
| Connect, pragma, BEGIN | .53/1.02 | .41/.86 | .45/1.03 |
| Exact count | 8.17/14.11 | 6.07/10.07 | 6.44/10.30 |
| Page through first SQLite step | 11.60/22.97 | .64/1.39 | .74/1.65 |
| Fetch remaining work and materialize rows | .13/.29 | .09/.16 | .10/.26 |
| Commit and close | .37/.86 | .20/.53 | .15/.50 |
| Handler Python including projection | .22/.63 | .20/.40 | .22/.47 |
| FastAPI response encoding | .54/1.36 | .52/1.20 | .58/1.30 |
| JSON render | .14/.31 | .13/.29 | .12/.21 |
| Other framework and TestClient | 4.45/7.81 | 3.99/6.06 | 4.11/6.23 |

Residuals use each request's own intervals. Framework includes dispatch,
request validation, response wrapping and scheduling. No separate output
model validator was added. Benchmark is in-process. Correlated probe
overhead and sampled commit are excluded from headline timing.

Across A/B/C dense warm blocks CPU seconds were 1.016–1.297,
.453–.469 and .422–.453 per 40 calls. Sampled incremental private commit
ranged from 49,152 to 1,695,744 bytes across dense probes, subject to
allocator reuse and 20 ms sampling. Dense files grew from 4,042,752 bytes
by 905,216 B or 1,323,008 B. Six additional transactions per plan
inserting 1,000 completed runs gave median 36.21/27.80/26.67 ms with
overlapping 13–62 ms observations. Write penalty inconclusive.
Dense Explorer p95 was 42.86–43.92, 60.33–65.11 and 35.12–36.52 ms.
B's adverse result warrants caution. Attribution remains uncertain.

Each instrumented listing used two data statements with blob access
forbidden. Nine query shapes per leg matched baseline body hashes including
deep and empty pages, tied dates, selectors, search, exact references
and absent recorded model parameters. Synthetic blobs have no payloads.
No permission logic, scientific computation or production change.
These tests do not establish independent authorization or scientific
qualification. Raw samples, scripts, plans and write results are in
.cache/stab-batch6a. Review rejected both forced plans after sparse
controls and insertion checks. Exact count and framework tails remain
material. Consistent 15 ms performance is unproven under this design.

Feasibility self-review 7.71 to 8.50 over 70/100 applicable rubric weight.
Correctness 8→9 after cross-leg body checks, testing 7→9 after sparse
and write controls, performance evidence 7→8 after attribution and
documentation 7→9 with raw samples. Isolation, design and compatibility
8 each for disposable scope, rejected complexity and scoped API parity.
Scientific evaluation, recovery and human UX were outside this experiment.
The score measures investigation quality and cannot clear the gate.

Next bounded slice should trace 32 SELECTs and 12 artifact reads
(34.43 ms HTTP p95) for pooling, preserving independent citation reopen
checks, then measure Explorer first useful render against wide profiles
and mixed load. Retain the passing measured 50 ms orchestration gate.
Stop before implementation or Batch 7.

## 2026-12-18 · STAB-09 Batch 6B · dcf7037

Accepted within disposable scope only. No Registry/index change (AUD-006
open), no Explorer edit. Local raw evidence under .cache/stab-batch6b.
Precommit wheel SHA256 73624c384dc7c3f1f18624e0f036c80b83e844e06a825dee07e112f128cea23b.
Reused Batch 5 installed baseline with unchanged application sources.
OpenAPI hashes matched, installed wheel members and served assets checked,
schema 5. Carry 115.91/120 kB gzip and 33.02/50 ms orchestration forward.

### Pooling

probe.py on 10k plus four synthetic records. TestClient packet POST,
one first, five warmups, 40 timed per leg, nearest-rank p95. CPU seconds
for 40, sampled private commit increment in KiB for whole leg.

| Leg | first ms | median | p95 | CPU | KiB |
|---|---:|---:|---:|---:|---:|
| A1 |23.90|21.19|26.52|0.766|632|
| B1 |32.57|10.18|13.92|0.375|72|
| B2 |18.57|10.99|13.03|0.406|248|
| A2 |22.13|18.85|24.51|0.781|820|

Historical 34.43 ms p95 was higher. Cold results mixed. Sampling can
miss peaks. Separate ten-call traces per leg reproduced 32 SELECTs,
12 logical reads and 3,508 bytes per packet. Candidate 20 SELECTs,
same reads and bytes, 3,020 response bytes. Previously each read
requeried digest (5.74–5.97 ms per packet) then verified (2.39–2.63)
and reopened. Inclusive read cost 10.32–10.52 fell to 1.99–2.50 ms.
File opens by code path 24 to 12, valid payload bytes read 7,016 to
3,508 before OS caching. Pair processing including validation and reads
10.79–11.02 to 2.37–2.99 ms. Citation construction under 0.12 ms.
Nested timings overlap.

Workspace authorization and revision watches still surround exact run
resolution. Per-answer named references bind both digest and size to
the run. Hash the same bounded bytes passed to existing record parsing,
split order and protocol checks. Reopen independently resolves and
verifies again. Reject cross-pass caching as it can hide file mutation.
red.txt reproduced redundant lookups. Same-size corruption, growth,
deletion, unauthorized scope, changed evidence, ordering and incompatible
protocols covered. Separate HTTP byte comparisons failed only on the
session-bound revision (same/ and warm/). Initial direct control correctly
rejected another service. session2.py used the index's own service and
confirmed exact same-session equality including pooled-score-unavailable.

### AUD-008 partial

explorer.py, browser.cjs, six fresh Chromium pages per fixture per build,
10k runs, loopback. Small 8 KiB automatic profile, wide 104,857,371 bytes
explicit only. Median list duration / response-end to first row mutation
/ navigation to first row in ms, then server CPU seconds and sampled
incremental private MiB for entire six-page block including mixed work.

| Build | Fixture | Requests | API transfer bytes | List | DOM delay | Row | CPU | MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | small |8|40263|51.85|41.30|329.75|1.20|8.16|
| B | small |8|40263|29.40|24.75|177.85|0.63|7.22|
| A | wide |7|9552|35.35|23.80|187.10|9.63|5.69|
| B | wide |7|9552|34.85|23.20|187.15|9.20|4.88|

Identical UI, sequential blocks, no causal speedup claim. DOM delay
includes scheduling. Ten list fetches during explicit profile peaked at
100.8 / 46.7 ms. Additional transfer.py sample (netwide.jsonl) took
14,006 ms for profile with 1.22 ms body phase, HTTP 200. Last small
sample profile 21.1 ms. Server CPU excludes browser. No sustained-load,
training, owner, whole-host or independent qualification.

list.py isolated candidate TestClient phases, five warmups then 40
instrumented calls each during other verification (13.json and 29.json).
Four statements, blob access trapped. Median main / latest completed
count 11.37 / 9.35 ms, page execution 14.00 / 9.62, serialization
0.47 / 0.07, JSON render 0.12 / 0.04, total median 32.84 / 25.64,
p95 56.18 / 45.41. Distinct scopes. Keep latest completed, overview,
workspace, build, snapshot and compact detail. No evidence to justify
dropping them or caching changing totals.

### Review and decision

70 installed Python checks passed, training case excluded, 35 Chromium
passed including terminal reconciliation. Scoped Ruff lint and format
passed. Self-review of bounded work, all 100 rubric weight sampled,
8.40 to 8.90/10. Functional 9, science 8 to 9 (same-session parity),
security 9, reliability 8 to 9 (mutation and terminal controls), testing
8 to 9 (installed suites), architecture 9, performance 7 to 8 (separate
transfer and SQL probes), compatibility 9, UX 8, documentation 7 to 9
(raw paths and failure record). Single host, limited fixtures, sampled
memory, no long contention or human UX checks limit confidence.

Recommend one bounded follow-up before closing Batch 6. First isolate
wide-profile parsing and validation CPU (highest cost, scientific risk),
then test joined count and order costs on matched filtered lists only
if warranted. Preserve exact rows, totals, validation and budgets.
Transfer and rendering changes have weaker evidence. No Batch 7.
Rollback by reviewed local revert of checkpoint then dcf7037.

## 2026-12-18 · Batch 6C · STAB-09 bounded stop

Local implementation dbbce77 and evidence regression 34fe6a0.
Raw .cache/stab-batch6c, Python 3.12.10, SQLite 3.49.1 on Windows 11.
A uses installed 6B. B uses offline sdist then wheel extracted into an
isolated import path with existing dependencies, SHA256
f2b0c65b104f0cc010fc5e1fc4428268d79a7a1263eeCd9ce05515f0c36b0534.
Precommit snapshot, no independent install or activation. Pool probes
reported AC at boundaries. No control of frequency, scheduling or cache.
Frozen definitions in scripts/measure_attribution.py, measure_scalability.py
and docs/performance/stage-74e-r1.md and stage-74e-r2.md.

### Wide profile

6B's 14.01 s was one explicit loopback profile during ten list requests.
write_fixture wide SHA256 57f0c51786b3f18e11096127167946f916ff0f0fc6e80cb7f017e09307dfc072,
104,857,371 bytes, 77,960 rows by 256 columns, repeated quoted multiline
text, decimal, empty and NaN. run.py A1 B1 B2 A2 on 10k records.
One first TestClient profile per fresh workspace after ingestion.
Mixed uses two profiles and limit 25 discovery, first plus five warmups
and 40 nearest-rank samples. CPU is whole process, memory sampled
incremental private commit. Results are observations, no profile tail claim.

| Leg | Isolated s | CPU s | KiB | Mixed s | Mixed CPU s | Mixed KiB | Explorer p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| A1 |7.586|7.47|364|10.92|11.59|2552|193.01|
| B1 |2.123|2.13|232|4.54|5.19|3256|136.73|
| B2 |2.148|2.14|452|4.63|5.33|2700|135.26|
| A2 |5.125|5.09|104|10.72|11.30|3232|180.49|

A1 separate controls (seconds / incremental KiB) verify 0.079 / 16,
line decoding 0.449 / 20, CSV including decode 1.178 / 12, response
with profile substituted but verification retained 0.085 / 44. Overlap
precludes addition. Two logical passes still read 209,714,742 bytes
per request. No collapsed hash pass, new buffer, sampling or cache.
Temporary allocation peaks and OS scheduling share not isolated.
No histogram on profile route. ColumnProfile already tracks first
nonblank spelling. While identical, conversion, text exceptions and
extrema tests were redundant. Count every missing or nonfinite occurrence,
resume full computation on first differing spelling. This fixture reduces
float attempts from 14,968,320 to 192. No general throughput claim.

red.txt reproduced redundant conversions. All four 30,941-byte profile
hashes match. exact.py matched 100 seeded profiles and histograms including
signed zero, Unicode, multiline, mixed, overflow and nonfinite inputs.
Candidate Chromium transfer.py, three contexts each, small/wide 8/7 API
requests, median first row 108.7/102.6 ms. Small automatic profile
5.6–6.7 ms. Wide explicit 2.228 s, body under 1 ms. No UI change.

### Decisions and failed gates

- AUD-008 partial, S7-004 failed. On a separate 25-run synthetic
  workspace, instrumented tall 100 MiB in-process R1 controls, 40
  samples. Idle, one, two and profile-plus-import p95 A 3.18, 82.85,
  243.10, 90.05 ms versus B 3.07, 71.84, 275.92, 230.26 ms.
  Candidate later cells overlapped other probes. Keep the adverse
  observations and avoid causal attribution. Two-profile target 100 ms.
  No active profiles, waiting or borrowed tokens at cell ends. Private
  bytes after import rose to 159.6/164.7 MB. Post-idle retention,
  cancellation under pressure and sustained soak unmeasured.
- S7-005 partial. Isolated tall control 9.20/9.71 s below 11 s in
  single observations only. Historical 12.412 s miss and original
  power/median bands remain open. S7-003/011 inconclusive on sustained
  memory and intermittent latency. S7-020 worker activation blocked.
  Scheduling, cancellation policy and isolation require separate approval.
- S7-016 scoped pass. sql.py reuses collections scale rows and 50-item
  windows, 200/1k/10k, synthetic template, 40 samples after first + five.
  Deep 9950 baseline p95 10.41–11.14 ms under 32 ms. Removing dimension
  joins for non-search count and window yielded 6.54–6.57 ms but counted
  25 versus 24 on a damaged workspace with a missing experiment.
  Reject. Four statements, no blob access enforced in list.py. Median
  10k limit 10 count 7.82 ms, page execution 9.03, fetch 0.048,
  metadata 0.098, serialization and rendering 0.364, framework 3.06.
  Latest completed remains distinct. S7-017 compact detail and S7-019
  many-experiment prior passes scoped, broader gates deferred.
- AUD-006 failed 15 ms historically, migrations rejected, no retrial.
  S7-022 Inspector deferred. Training contention and restricted runtimes
  unmeasured. Carry 115.91/120 kB gzip and 33.02/50 ms orchestration.
- Pool A/B p95 6.44/7.16 ms (one block each, no speed claim),
  20 SELECTs and 12 reads / 3,508 bytes both. Independent reopening
  preserved. Replacement at open and oversize tested deterministically.
  Schema 5, OpenAPI and served assets verified. 97 Python passed,
  two training cases excluded. 35 Chromium passed. Scoped Ruff passed.

### Self-review and stop

A reverse-order tall pair repeat after other checks finished still failed
(A/B idle 5.03/7.74 ms, concurrent p95 285.04/307.79 ms, slower job
27.55/27.43 s). Both completed. Host drift and candidate p95 increase
remain unresolved. control.py left SQLite handles open on Windows.
Removed only the two verified temporary remnants and reran with explicit
close (closed.py). Both cleanup checks passed. Ten output hashes matched.
Wide histogram A/B 1.207/1.307 s, wide 10 MiB profile 0.796/0.317 s.
Varied-value separate blocks disagreed. Three ABBA cycles in varied.py
gave 0.331/0.339 s medians for 5,000 by 256 changing values. Small
adverse difference, no established general speedup or nonregression.

Self-review 8.10 to 8.70/10, 100/100 applicable weight sampled.
Functional 9 (bounded data), science 8 to 9 (seeded exact parity),
security 8 to 9 (replacement and size tests), reliability 7 to 8
(handle correction, repeats, sustained recovery open), testing 8 to 9
(installed regressions), architecture 9 (one observer, risky SQL rejected),
performance 6 (contention failed), compatibility 9 (one environment),
UX 8 (automated browser only), docs 7 to 9 (failed trials, reproducible
fixtures and limits recorded, local logs). No independent verification.

End optimization here. For proposed Batch 7 freeze committed-source
package and reference hashes, rehearse disposable schema 5 upgrade and
rollback, run integrated offline authorized regression and browser suites,
compare matched idle and loaded bands with explicit power records, verify
cleanup and resource retention. Record separate decisions on scheduling,
Registry, named deferrals, independent install, human accessibility and
scientific holdouts before any release. No activation. Roll back via
reviewed local reverts of this record, 34fe6a0 then dbbce77.

## 2026-12-18 · Batch 7 integrated qualification hold

[Candidate report, risks, evidence and rollback](batch7.md) and
[83-record handoff](stabilization-batch1-crosswalk.md). Committed package
source c7f82ed, later exact test-label correction 1ba95f7. No production
changes. Python 343/343 selected after worker harness recovery, Chromium
121/124 after fixture corrections. Two mobile focus failures and one
unverified historical navigation journey. Dense Registry, deep pagination
and concurrent responsiveness missed gates. Earlier exceptions retained.
Schema 5 archived copy round-trip passed. No owner refresh, release or
activation. Stop pending owner decision on narrow UI remediation and
performance policy. Review local reverts of this documentation then
1ba95f7 to return tracked content to candidate source.

## Batch 7A targeted qualification

[Qualification, scheduling proposal and rollback](batch7a.md). Corrected both
360 px mobile prediction failures and verified the recorded-fixture Playground
journey with the live evaluator gated. Fixed the Ruff assertion formatting
exception. Clean candidate source f370605, 56 Python and 19 installed Chromium
passes, 115.99 kB gzip entry and schema 5. Performance and runtime gates remain
open. Production release and owner refresh remain blocked.

## 2026-12-19 · Batch 7B disposable profiling worker feasibility

[Report, measurements and decision](batch7b.md). Installed worker passed the
measured dual-profile responsiveness cells with both jobs complete, and failed
the tall service-time gate. Admission remains local to each supervisor. Preserve
inline production execution, owner and release holds, and all runtime gates.
The next decision is whether to approve a narrowly scoped shared ownership and
admission design. Registry remediation remains separate.

## 2026-12-20 · Batch 8 profiling feasibility and admission design

[Decision and evidence](batch8.md). Exact repeated-row prototype rejected after
reverse-order contention misses. Keep the existing resource limits and inline
execution. Regression e30db35, 20 focused tests passed. Next approval is a
disposable ownership and recovery proof across workspaces. No activation.

## 2026-12-20 · Batch 9A ownership and recovery proof

[Evidence and decision](batch9a.md). 100 races had one owner each. Creation-time
Windows job binding reaped all 30 observed children after controller exit.
Pre-intent reservations recovered with verified controller handles. Later
interruptions retained capacity. Warm and locked p95 exceeded their latency
screens. Stop before 9B. No production change or worker activation.

## Batch 9 closed at 9A

Owner accepted the 9A stopping point and deferred 9B. Preserve the recovery
and latency failures. Keep production profiling inline, with existing release
and runtime gates. The proposed next batch is a time-boxed browser rendering
correction for S7-022, subject to approval. Full-profile transfer and broader
Dataset Inspector qualification remain open.

## S7-022 bounded Dataset Inspector browser checkpoint

[Installed evidence](performance/s7-022-browser-rendering.md). Application
af45c108 limits rendered table and numeric choices to 50 each with exact
snapshot and column selection. Seven focused Chromium and 13 Python passes
across applicable fixtures. Full-profile transfer remains open. No backend,
schema, owner or activation changes.

## Studio-to-analysis saved job handoff

[Installed checkpoint](studio-analysis-handoff.md). Failed and cancelled
Studio shortcuts lead to exact saved diagnostics. Narrow Back focus verified
after closing the drawer. Source 46752ac. 38 Python passes, 14 of 16 installed
Chromium checks passed, and five additional narrow Back repeats passed.
Two adjacent palette failures reproduced on the prior wheel. Keep current
release and runtime gates. Recommend Stage 10D reviewer coordination next.

## Stage 10D reviewer readiness

[Reviewer instructions](c1/stage10d-reviewer-readiness.md) and
[scoring worksheet](c1/stage10d-scoring-worksheet.md). Clean model-free
wheel from 19062fb, SHA-256
c643b3f66dbf2716c5a4d4ad4aae57659456e14d082583f286fa1a22f4a7566f.
All 71 package members match committed source and installation. Served bytes
and schema 5 verified. 26 focused Python checks passed, one training case
excluded, one existing TestClient warning. Separate development rehearsal
verified authorized reopening, denied-source audit and refusal to overwrite
the original capture. Trial workspaces cleaned. The sdist omits the two
helper scripts, so the issued reviewer kit supplies a verified helper archive
from the same source with the capture adapter and exact environment manifest.

Download the local kit from .cache/stage10d-readiness/stage10d-reviewer-kit.zip
with SHA-256 2afc98e89a7e0447bed73601288d68cc6db9b4867b99193fcf06c7739c54ab93.
No independent holdout material was collected, accessed or scored. AUD-010
remains blocked on reviewer freeze and separate scoring approval. Keep
historical 0/3 explanations and 1/4 lexical complete sets. No runtime,
production, schema or release changes.

Scoped self-review 8.22 to 8.94/10 over 90/90 applicable rubric weight.
Functional 8→9, science 9→9, security 8→9, recovery 8→9, testing 8→9,
maintainability 9→9, compatibility 8→8 and documentation 7→9. Independent
scoring and independent installation remain unverified. Performance and
UI were outside this readiness checkpoint. The helper archive and the
exclusive capture output were checked from the actual reviewer procedure.

[Earlier CPU LoRA proposal](stage11b-early-cpu-proposal.md) is available
for separate review. The next engineering decision is a read-only decision
packet for a tightly bounded disposable 11B trial. Current roadmap order,
containment, reciprocal admission and recovery gates remain in force.

## Docker qualification Pass 1 preflight

Verified pass from .cache/docker-qualification/pass1-20261221-063102Z-15364.
From 06:31:02.060Z to 06:31:02.712Z on 2026-12-21 the selected physical
Wi-Fi GUID 6e96c8a7-56cb-4f0d-85fb-8c6e52d19250 was disabled, the unchanged
guard found zero default routes and zero connected hardware links, both WSL
distributions and the Docker service were stopped, and no watched runtime
process was present. Internal WSL virtual interface routes remained.
preflight.json SHA-256 676b3c0ab4d5989b92836a408587ef1714a074581cfbd86ec6bdbE139f5db7c5.
transcript.txt SHA-256 2f6893f9b6bfeb0237cc364a3691ff9767ec560f17030fa1c52d3d09323a3adb.
Preserve the earlier retained-route rejection. Pass 1 establishes a point-in-time
offline precondition only. Pass 2 inventory is proposed. Before starting
Desktop, require applicable evidence of no existing auto-start workloads.
No engine startup or container execution occurred in this checkpoint.

## 2026-12-21 — Objective 1 managed dashboard

[Launch, evidence and rollback](owner-review.md#objective-1-checkpoint--2026-12-21).
Verified e685567 at 8010 with repeated shortcut reuse, disposable shutdown
and C4 rollback. Development only. Await review before Objective 2.

## Objective 2 — trusted local Laboratory, 2026-12-21

Owner-approved connected Windows development profile. See
[Laboratory usage and trust boundaries](llm-laboratory.md) and
[managed rollback](owner-review.md). Implementation c95e703, corrected
history fc5b881, desktop pin c191fb7. The wheel from
fc5b881ff61a29cbfb61265859ad35182bc6a8c2 has SHA-256
259833ade2bf96b129c67dba5e934a25dcef5286d970f84f388384622cf4a48e.
All 73 package members matched. The dashboard entry measured 114.24 kB gzip.
66 focused Python and 3 installed browser tests passed. The 19 launcher
tests passed again after pinning. TypeScript, scoped Ruff and build passed.

Three installed Qwen CPU responses completed in 3.503, 3.866 and 3.455 s
from browser submission through UI completion. First case text took
906, 906 and 891 ms inside the service. Generation rates were 75.93, 74.70
and 71.59 tokens/s. The model answered simple arithmetic and color questions
incorrectly. Cancellation took 164 ms during output and 892 ms at startup
through UI completion. Confirmed partial evidence, concurrent refusal,
owned server interruption, journal recovery, five exact record round trips
and two ordered results after restart. One interrupted run showed 657170432
bytes peak job commit at the first sampled text frame. No sustained benchmark.
Schema 5, healthy storage and four owner table fingerprints matched after
locked backup, two-slot rehearsal and shortcut reuse. Inference tests used
only disposable records.

Local evidence under .cache/obj2 includes red-ui.txt, browser3.txt, final.txt,
final.json, recovery.txt, compare.txt, pw.txt, suite.txt and backup-final.
The initial browser selectors and installed fixture server configuration
needed correction. The first rehearsal directory failed the runtime lookup
and rolled back. The corrected sibling directory passed. The final snapshot
check used an absolute database path after a relative-path invocation failed.

Self-review 8.10 to 8.65/10, 100/100 weight sampled. Function, architecture,
compatibility and documentation 9 for the bounded installed workflow,
reuse, rollback and evidence. Science, security and performance 8 for
limited answer quality, software trust and small samples. Reliability
and testing 7 to 9 following crash recovery and installed replay. UX
6 to 9 after reproducing misleading cancellation labels and verifying
the evidence-based outcome. Wider hardware, extended loads and human
accessibility review remain unmeasured. S9-001 and S9-002 remain open.
Await owner review before synchronization or further development.

## Compact dashboard sidebar

The installed candidate at e1129b0 reduces sidebar spacing and moves the
desktop toggle into the sidebar header. The mobile opener remains in the
main header. At 1536 × 840 CSS pixels the sidebar fit without scrolling,
compared with 44 px of overflow on the previous build. Checks at 1024 and
801 px desktop widths, 390 px mobile width and 200% CSS zoom preserved
access to the final link. Three focused Playwright and 19 launcher tests
passed. The exploratory wider browser filter also selected two tests
requiring seeded run artifacts. Those failed on the empty workspace and
were excluded from the focused rerun. Native Chrome zoom and the owner's
usual window are pending visual review.

Frontend entry 114.25 kB gzip. All 73 wheel members matched.
Wheel SHA-256 8d53ca340c2cb4c11929f025ec9d36fd0021e4c31e2babbf9ff4a942ffb0d5d0.
Owner backup, disposable rehearsal and matching workspace identities
verified. The existing shortcut reused the refreshed port 8010 listener
and the Objective 2 Laboratory remained available. Previous wheel and
frozen references retained. Local evidence under .cache/sidebar.

## 2026-12-22 - Objective 3 accepted at 5b1e3e0

Owner-reported Wine Ridge regression predicted alcohol from 13 features.
The owner inspected all 35 validation predictions and recalculated MAE,
RMSE and R-squared. All matched the dashboard. See
[Objective 3](objective3-regression.md) for installed checks and limits.
Next step is review of the Objective 4 Playground plan.

## 2026-12-22 - Objective 4 ready for owner review

Installed 75fa0b2 through launcher pin 154d119. Studio Ridge and decision
tree Playground matched 169 validation rows across five disposable fits.
[Protocol and limitations](decisions/studio-numerical-inference.md).
Historical records remain unchanged. Stop before push or Objective 5.

## 2026-12-22 - Objective 4 accepted at d30de1a

The owner accepted the qualified scope. Owner-supplied independent browser
findings for the Iris Ridge model confirmed exact prediction parity,
successful inference after editing inputs and invalidation of stale results.
The invalid classification configuration was correctly refused. Generalized
decision-tree support rests on the earlier installed qualification, with
no additional owner tree trial claimed. See the [inference record](decisions/studio-numerical-inference.md).
Next step is review of the Objective 5 clustering plan.

## 2026-12-22 — Objective 5 installed development review

Approved typography 4916c7e (launcher ada1cbb) preceded K-Means ca4bf5f,
compact centroids and Registry checks 2e3ad9a. Packaging rejected a CRLF
input mismatch. Rebuilding after Prettier normalization produced clean
045c71b4caf050715a791d740ccc10be3051a0e5 (launcher 1e4a6c9).
Wheel SHA-256 f07f6cefd18eae3a9c6596bf8bb9b330ff7c6d83c2665c58a7f95bfbd2466218.
See [API protocol](api.md#studio-exploratory-clustering-v1).

Disposable installed Iris (150 rows, four features, species excluded)
matched sklearn assignments, centers, inertia and silhouette. Three clusters
gave sizes 53/50/47 and four gave 56/25/44/25. ARI 0.8065597016253838.
Mixed tasks refused. Tree and Ridge training, Registry lookup, six numerical
assignments and stale digest refusal passed. Chromium checked configuration,
exact display, paging, prediction invalidation and comparison, with no page
overflow at 1440 or 360 px on the results view. Entry 117.56 kB gzip.
120 focused tests passed, three historical workspace fixtures skipped and
one TestClient deprecation warning. 19 launcher checks passed. Evidence
under .cache/obj5 (suite.txt, final.txt, final-evidence, browser.txt,
cleanbuild.txt, refresh.txt, backup). The schema 5 snapshot matched after
both rehearsals and managed startup. For rollback restore the previous
launcher pin via reviewed revert of 1e4a6c9 and managed switch to retained
4916c7e after verifying ownership and backing up current data.

The original readiness rehearsal failed. Installed Ollama SHA-256 starts
78b35355 versus trusted c1cca293. Both prior and current dashboards discover
Qwen but refuse generation. Verified unchanged refusal only, no new trust.
Self-review in rubric order 8/9/8/8/8/8/-/9/7/7 to 9/9/8/9/9/8/-/9/9/9
(8.11 to 8.74 of 10, weight 95/100). Compact summaries and exact display,
comparison corruption tests, API documentation and rollback checks improved
the score. Limits include shared-library numerical checks, first-two-axis
plots, manual feature exclusion, untested archived environments and human
accessibility, no new containment proof or worst-case performance benchmark.
Owner review pending. No push or Objective 6.

## Objective 5 owner acceptance

The owner completed hands-on review and accepted the clustering workflow
within its implemented and qualified scope. No additional measurements or
test cases were reported. The earlier Laboratory identity refusal remains
a separate qualification matter. Next is Objective 6 planning only.

## Trusted-local Laboratory requalification after Objective 5

Windows reported a valid Ollama Inc. Authenticode signature and installed
version 0.40.25. SHA-256 78b3535503c3a79d6b8cd6eb1ae5819497b31b4ce73eac458a7c0bb1be1130ff
differs from the historical 0.40.13 pin. The previous refusal was correct.
Only trusted-local Qwen 2.5 0.5B Q4_K_M changed. The historical offline
profile, S9-001 and S9-002 are unchanged. No OS egress guarantee.

Clean installed 7d7b9ff, launcher 3ae5229. Three synthetic prompts completed
(first text visible in 6579/3450/3493 ms). Cancellation during streaming
retained partial text, cancellation before output retained zero cases.
Browser-observed cancellation to UI completion was 292/871 ms respectively.
Two history records reopened. The generic failed wrapper preserves the exact
cancelled evidence state. All five named jobs exited, no dedicated listener
or new scratch remained. Initial cleanup reporting assumed a generated case
for early cancellation. Corrected the check and verified the same records.
14 Laboratory and 19 launcher tests passed. Local evidence in .cache/ollama25
(signature.txt, before.json, red.txt, unit.txt, browser.txt, final.json,
cleanup.txt, refresh.txt). Locked backup, both rehearsals and healthy schema
5 owner startup verified. Revert the launcher pin and perform a managed switch
to retained 045c71b with fresh backup for rollback. Expect generation refusal
with this executable on that build. No owner prompts used.
