# Persistent Stage 7 owner review

## Current development shortcut — Objective 2

The existing shortcut now selects `.cache/lab-fc5b881/runtime` on port 8010
with the [trusted local profile](llm-laboratory.md). Keep its verified slot
and the previous installation. For rollback, stop via
`.\scripts\Start-OwnerReview.ps1 -Action Stop`, then run
`.\scripts\Start-OwnerReview.ps1 -Action Start -Runtime .cache\studio-e685567\runtime`.
Use the browser directly for the previous build. Stop it before using
the shortcut again. This switches installed code and preserves current data.
The records below document earlier builds.

The review workspace is relative to the Stage 7 checkout at `.cache/owner-review/workspace`. It contains newly trained Wine logistic regression and decision-tree runs. It uses schema 5 and a separate loopback server on port 8010. No personal workspace was opened. Port 8000 had no listener during preflight. Stable main and the peeled rc6 tag resolved to `e2efaf9`.

The original editable environment imports current RC6 source from the main checkout. Its installed distribution metadata remains `0.2.0rc3`, and its editable registration points to the main checkout. Editable source follows the checkout while distribution metadata changes at installation. The Stage 7 checkout has its own verified `.stage7-venv`, with Python 3.12.10 and development source corresponding to the accepted `ee2c1d3` application. Its installed distribution still reports `0.2.0rc6`. The existing environment was reused offline. The launch record includes the application source path, commit, interpreter and compiled asset SHA-256 values. Served asset hashes were checked against the checkout.

## Start, stop and refresh

Use the installed runtime commands below. The previous editable launch at `07cfea5` is the migration baseline.

For stable RC6, the separate launcher requires the operator to name the already-existing stable workspace explicitly:

```powershell
& ./scripts/Start-StableRC6.ps1 -StableRoot 'C:/AI/Projects/PERSONAL/ml-workspace' -Workspace 'C:/path/to/the/stable/workspace'
```

Use Ctrl+C in that terminal. The stable launcher was parsed and reviewed. The owner’s actual stable workspace and launch were outside this verification.

## Walkthrough

- [Tree predictions](http://127.0.0.1:8010/#/runs/fe5fa2e697a44416be54c27e9f73785a?tab=predictions). Read per-class precision, recall, F1 and support. The confusion matrix uses actual classes as rows and predicted classes as columns. Select a cell to filter the validation rows, then inspect a row for its recorded probabilities, snapshot features and evidence reference.
- [Wine disagreement analysis](http://127.0.0.1:8010/#/compare?left=871f1bcc78264a41b016ed4b07d174aa&right=fe5fa2e697a44416be54c27e9f73785a). Expand Prediction disagreements, filter by outcome and select a row for both recorded predictions and evidence. Three of 36 labels differ, with the same three differing in correctness for this pair.
- [Tree Playground](http://127.0.0.1:8010/#/runs/fe5fa2e697a44416be54c27e9f73785a?tab=playground). Choose a validation sample, search for Proline and press Enter. Enter an invalid token and submit to inspect the field error. Clear a second field to see the linked summary. Reset, jump to prediction actions and Predict. Use View computed result and expand Computation receipt. Compare the separate recorded result. Sample replacement recovery can be inspected when a replacement fails.
- [Tree artifacts](http://127.0.0.1:8010/#/runs/fe5fa2e697a44416be54c27e9f73785a?tab=artifacts). Expand SHA-256, copy the exact digest, preview a supported text artifact, and refresh. Collections above 50 show both pagers. These genuine reference runs fit on a single page. [Verified large-collection captures](performance/stage-74e-worker-ui-qualification.md#captures-from-installed-wheels).
- [Logistic Playground](http://127.0.0.1:8010/#/runs/871f1bcc78264a41b016ed4b07d174aa?tab=playground) reports withheld inference. Logistic training, recorded predictions and supported reruns are separate capabilities. Historical runs can lack prediction evidence. The profile worker is packaged and inactive. Dataset Inspector remains a proposal.

## Version and build identity proposal

S7-010 remains open. Review a PEP 440 development version such as `0.2.0rc7.dev1`, its lockfile and installed distribution metadata together. Keep published RC6 instructions and source-digest allowlists intact. Produce an embedded manifest at build time containing package version, build designation, full commit, digest of the shipped source, canonical frontend asset manifest digest and explicit dirty state. A wheel should never infer identity by reading Git at runtime. Define how dirty local builds are labelled and forbid dirty release manifests.

Add a concise dashboard label and expandable details via an additive read-only build endpoint or packaged manifest. Compare base/ML wheels and editable builds offline, verify package and served-assets identity, check old API consumers and archived reruns, and test accessibility. Keep launcher checks in CI or equivalent local scripts, including occupied ports and workspace lock conflicts. The current local launch record is a diagnostic bridge. The approved implementation is recorded below.

## Installed owner-review runtimes

The managed review application uses an offline wheel runtime dedicated to its
checkpoint. The editable environment remains available for development and
packaging. The API and its isolated Python rerun worker resolve the same wheel.
The previous wheel remains available for rollback. Both use the existing
review workspace, and the application owns its existing OS workspace lock.

The build endpoint is additive. It verifies backend and shipped frontend bytes
at API startup. The running dashboard compares its embedded frontend input
digest with the server's expected digest independently. This browser comparison
covers the client input identity. The refresh procedure separately checks each
served resource against the wheel's asset inventory.

The export script reads the committed Git tree into a staging directory before
creating the manifest. Backend inputs are package-relative Python and SQL
files. Frontend inputs are the Vite and TypeScript configuration, package and
lock files, HTML, source and public files. The shipped inventory contains the
finished static files, using sorted POSIX paths. The manifest and transient
Python caches are excluded from the backend identity. The manifest records
the source commit after the static assets exist, permitting an archive to be
built into a wheel without Git.

Manage a verified runtime from the Stage 7 PowerShell checkout:

```powershell
$runtime = (Resolve-Path '.cache/owner-review/runtimes/c82316e').Path
$previous = (Resolve-Path '.cache/owner-review/runtimes/07cfea5').Path
& .\scripts\Start-OwnerReview.ps1 -Action Inspect
& .\scripts\Start-OwnerReview.ps1 -Action Stop
& .\scripts\Start-OwnerReview.ps1 -Action Start -Runtime $runtime
& .\scripts\Start-OwnerReview.ps1 -Action Refresh -Runtime $nextVerifiedRuntime -RollbackRuntime $runtime
Invoke-RestMethod http://127.0.0.1:8010/api/v1/build
```

Refresh verifies the candidate and the currently running rollback slot before
requesting shutdown. It checks database integrity and selected table fingerprints
around the switch, and checks referenced content through the storage API. Start
and Refresh accept `-Models` for an explicit local model directory, with the
current `OLLAMA_MODELS` and then `~/.ollama/models` as fallbacks. The managed
record stores the resolved directory and the two Laboratory environment values.
Rollback restores those recorded values. Directory selection alone grants no
runtime or model qualification. A live record without environment identity
requires a separately approved Stop and Start before managed Refresh is available.

If the managed process exited abruptly, supply the original verified runtime
from the launch record to `-Action Recover -Runtime $runtime`. Recovery checks
the workspace, slot and installed runtime inventory, requires an absent PID and
listener, acquires all three workspace locks and reserves the loopback port
exclusively. It rechecks the record and archives it as `active.stale-*.json`,
leaving application data intact. A live PID, including a reused one, or any
uncertain ownership causes refusal. Recovery never starts or signals a process.
For a legacy stale record with no backend identity, the comparison is limited
to the recorded slot and assets and the explicitly supplied verified runtime.

## Stage 10 activation

The controlled refresh switched port 8010 from `9205ff2` to the previously
qualified installed wheel `4881089`. Activation did not build a new wheel.
The initial preflight found a stale launch record with an absent PID and
listener. Under all three workspace locks and an exclusive loopback bind,
the operator verified the record and workspace, then archived the marker.
The managed launcher restored `9205ff2` and verified its live build before
performing the authorized Refresh. That archive preceded the managed recovery
operation. See [S10-001](ISSUES.md#stage-10-owner-activation).

The activation record is in `.cache/stage10/activation/`. Before and after
fingerprints match for all database tables. Schema 5 passed integrity and
foreign-key checks. Storage verification reported healthy. There are one
dataset, one dataset version, 12 runs, two experiments, 18 artifacts and
15 blob records. All 13 served files matched the verified slot. Read-only
owner smoke checks covered structured answers, search, citation inspection,
Registry, detailed runs, predictions, comparison, dataset profiles and
Training Studio recipe and column inspection. The owner Laboratory reports
generation disabled, and the existing disposable wheel rehearsal checked
direct rejection with inherited qualification settings.

If rollback is approved, run from the Stage 7 checkout while the managed
Stage 10 listener is healthy.

```powershell
& .\scripts\Start-OwnerReview.ps1 -Action Refresh `
    -Runtime '.cache/owner-review/runtimes/9205ff2' `
    -RollbackRuntime '.cache/stage10/wheel-release/runtime'
Invoke-RestMethod http://127.0.0.1:8010/api/v1/build
```

Confirm commit `9205ff2`, matched verification and schema 5.
The rollback uses the same owner workspace.

## Global search toolbar activation

The managed launcher refreshed port 8010 to verified wheel `0101612`.
All 13 served files matched and every owner database table fingerprint stayed
the same. Schema 5 and storage integrity passed. Live Chromium verified the
toolbar trigger, Ctrl+K, Escape, focus restoration and Workspace Intelligence.
The owner Laboratory reported generation disabled. A disposable wheel
rehearsal also exercised direct rejection with inherited qualification settings.
Evidence is under `.cache/toolbar/`.

The retained rollback runtime is `4881089`. From the Stage 7 checkout:

```powershell
& .\scripts\Start-OwnerReview.ps1 -Action Refresh `
    -Runtime '.cache/stage10/wheel-release/runtime' `
    -RollbackRuntime '.cache/toolbar/wheel/runtime'
```

## Stage 10 C4 owner activation

On 2026-12-14 the managed launcher refreshed port 8010 from `0101612` to
the already verified installed wheel `6bf8b12`. The installed package
matched the recorded wheel SHA-256
`e570be47a5d69be0f67fb79b2cf3094dce6d14de163f06885a42c6a997fd6ddb`.
The live manifest matched on schema 5, and all 13 served files matched
their installed hashes. The read-only snapshots matched across all 10
database tables, both dataset identities and all 15 payloads. Database
integrity and foreign key checks passed. Records and payload identities
remain local in `.cache/c4/activation/`.

Live Chromium verified both Intelligence workflows, the existing
structured answer, keyword evidence and citation freshness, explicit
ambiguity selection and local trace download. The scientific packet
verified that two existing runs shared validation rows and metric
definitions and withheld a pooled score because no authoritative
evaluation supported it. The citation reopened from the owner records.
Light and dark themes, the global search button, Ctrl+K, Escape and focus
restoration passed.

The installed OpenAPI contract includes the packet route and nested request
schema correction. In a disposable workspace, direct semantic and
generation requests were refused and inherited Laboratory qualification
settings left generation unavailable. The passing focused Python results
follow the initial exact endpoint-catalog failure. Independent explanation
qualification remains open. [C4 qualification](c1/c4-results.md)

To return to the verified rollback runtime from the Stage 7 checkout:

```powershell
& .\scripts\Start-OwnerReview.ps1 -Action Refresh `
    -Runtime '.cache/toolbar/wheel/runtime' `
    -RollbackRuntime '.cache/c4/wheel/runtime312'
```

Confirm matched build `0101612` on port 8010. Rollback switches runtimes
against the same schema-5 workspace.


## Objective 1 checkpoint — 2026-12-21

Double-click **ML Workspace — Development** on the Windows desktop. The
shortcut uses system Windows PowerShell and scripts/Open-Development.ps1.
It opens http://127.0.0.1:8010/ after managed verification. Closing the tab
leaves the server running. Keep the checkout, .stage7-venv and both cached
runtime slots intact. Check .cache/owner-review/desktop-launch.log and
wheel-server.log if startup fails. Never delete active.json to force startup.
Recovery remains a separate verified operation.

From the stage-7 checkout, stop with:

```powershell
.\scripts\Start-OwnerReview.ps1 -Action Stop
```

For C4 rollback only, after confirmed stop:

```powershell
.\scripts\Start-OwnerReview.ps1 -Action Start -Runtime .cache\c4\wheel\runtime312
```

Stop C4 before using the shortcut again. No workspace restore is required.
The shortcut pins the verified inventory of e685567391a610213efce1c5d5cb3adb3a289041
(wheel SHA-256 ed30fa2c7e57485bf1e4c6bf42f199be161c0fd597394f9704c8831f20a5b6eb).
Future updates require deliberate slot and inventory verification.

Historical Windows 10054 errors in .cache/owner-dev-19062fb/rehearsal and
the transport probe showed a Proactor cleanup path skipping detach. The
managed server uses Uvicorn's selector loop and graceful exit flag. Recheck
the binding and workspace lock against the CLI on future upgrades. The regular
CLI and wheel are unchanged. Two 32-reset cycles and candidate/C4/candidate
rehearsal all passed shutdown including process exit, marker and lock checks.
All 73 package files matched, 18 blobs healthy, schema 5 and four table
fingerprints preserved. Guarded stale C4 recovery succeeded. Initial shortcut
target resolved to the Codex shell directory and failed. Pinning system
Windows PowerShell fixed launch. Two desktop launches used PID 29924.
Chromium checked two recorded Studio rows. Generation stayed disabled.
Evidence and verified backup are local under .cache/objective1/ including
backup/workspace. Launcher tests 19 passed and scoped Ruff checks passed.

Self-review 7.81 to 8.75/10, 80/85 applicable weight. Function 7 to 9 and UX
6 to 9 after shortcut correction and reuse verification. Testing 8 to 9 with
live navigation, docs 7 to 9 with rollback guidance. Security and compatibility
9 each for identity refusals and C4 rehearsal on this machine. Recovery and
maintainability 8 each given finite reset coverage and separate managed
server setup. Recheck after Python or Uvicorn upgrades. No reboot or extended
soak, accessibility study or latency measurement. Performance unscored,
scientific calculations unaffected. Development access only.
