# Persistent Stage 7 owner review

The review workspace is relative to the Stage 7 checkout at `.cache/owner-review/workspace`. It contains newly trained Wine logistic regression and decision-tree runs. It uses schema 5 and a separate loopback server on port 8010. No personal workspace was opened. Port 8000 had no listener during preflight. Stable main and the peeled rc6 tag resolved to `e2efaf9`.

The original editable environment imports current RC6 source from the main checkout. Its installed distribution metadata remains `0.2.0rc3`, and its editable registration points to the main checkout. Editable source follows the checkout while distribution metadata changes at installation. The Stage 7 checkout has its own verified `.stage7-venv`, with Python 3.12.10 and development source corresponding to the accepted `ee2c1d3` application. Its installed distribution still reports `0.2.0rc6`. The existing environment was reused offline. The launch record includes the application source path, commit, interpreter and compiled asset SHA-256 values. Served asset hashes were checked against the checkout.

## Start, stop and refresh

From the Stage 7 checkout in PowerShell:

```powershell
& ./scripts/Start-OwnerReview.ps1 -Background
Invoke-RestMethod http://127.0.0.1:8010/api/v1/health
& ./scripts/Start-OwnerReview.ps1 -Stop
```

Open [the owner review dashboard](http://127.0.0.1:8010/). The foreground variant omits `-Background` and stops with Ctrl+C in that terminal. Background shutdown uses a launch-specific marker rather than killing a PID. Wait for `.cache/owner-review/active.json` to disappear before restarting. Logs and the running identity are in that directory. The CLI authoritatively binds the port and acquires the workspace lock. Leave any unknown listener or stale identity record for explicit inspection.

For stable RC6, the separate launcher requires the operator to name the already-existing stable workspace explicitly:

```powershell
& ./scripts/Start-StableRC6.ps1 -StableRoot 'C:/AI/Projects/PERSONAL/ml-workspace' -Workspace 'C:/path/to/the/stable/workspace'
```

Use Ctrl+C in that terminal. The stable launcher was parsed and reviewed. The owner’s actual stable workspace and launch were outside this verification.

After each accepted implementation, run automated and package verification, commit accepted source and built assets, stop the owned review process and refresh from the committed bundle. Build with `npm run build` from `frontend` when frontend inputs change, and verify that the regenerated bundle matches the committed assets. Editable source changes need a restart. Reinstall offline only when lock or package metadata changes require it. Compare the served assets and launch identity, record owner routes and screenshots, and record feedback and remaining issues.

## Walkthrough

- [Tree predictions](http://127.0.0.1:8010/#/runs/fe5fa2e697a44416be54c27e9f73785a?tab=predictions). Read per-class precision, recall, F1 and support. The confusion matrix uses actual classes as rows and predicted classes as columns. Select a cell to filter the validation rows, then inspect a row for its recorded probabilities, snapshot features and evidence reference.
- [Wine disagreement analysis](http://127.0.0.1:8010/#/compare?left=871f1bcc78264a41b016ed4b07d174aa&right=fe5fa2e697a44416be54c27e9f73785a). Expand Prediction disagreements, filter by outcome and select a row for both recorded predictions and evidence. Three of 36 labels differ, with the same three differing in correctness for this pair.
- [Tree Playground](http://127.0.0.1:8010/#/runs/fe5fa2e697a44416be54c27e9f73785a?tab=playground). Choose a validation sample, search for Proline and press Enter. Enter an invalid token and submit to inspect the field error. Clear a second field to see the linked summary. Reset, jump to prediction actions and Predict. Use View computed result and expand Computation receipt. Compare the separate recorded result. Sample replacement recovery can be inspected when a replacement fails.
- [Tree artifacts](http://127.0.0.1:8010/#/runs/fe5fa2e697a44416be54c27e9f73785a?tab=artifacts). Expand SHA-256, copy the exact digest, preview a supported text artifact, and refresh. Collections above 50 show both pagers. These genuine reference runs fit on a single page. [Verified large-collection captures](performance/stage-74e-worker-ui-qualification.md#captures-from-installed-wheels).
- [Logistic Playground](http://127.0.0.1:8010/#/runs/871f1bcc78264a41b016ed4b07d174aa?tab=playground) reports withheld inference. Logistic training, recorded predictions and supported reruns are separate capabilities. Historical runs can lack prediction evidence. The profile worker is packaged and inactive. Dataset Inspector remains a proposal.

## Version and build identity proposal

S7-010 remains open. Review a PEP 440 development version such as `0.2.0rc7.dev1`, its lockfile and installed distribution metadata together. Keep published RC6 instructions and source-digest allowlists intact. Produce an embedded manifest at build time containing package version, build designation, full commit, digest of the shipped source, canonical frontend asset manifest digest and explicit dirty state. A wheel should never infer identity by reading Git at runtime. Define how dirty local builds are labelled and forbid dirty release manifests.

Add a concise dashboard label and expandable details via an additive read-only build endpoint or packaged manifest. Compare base/ML wheels and editable builds offline, verify package and served-assets identity, check old API consumers and archived reruns, and test accessibility. Keep launcher checks in CI or equivalent local scripts, including occupied ports and workspace lock conflicts. The current local launch record is a diagnostic bridge. Version changes and UI build metadata await separate approval.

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
& .\scripts\Start-OwnerReview.ps1 -Action Inspect
& .\scripts\Start-OwnerReview.ps1 -Action Stop
& .\scripts\Start-OwnerReview.ps1 -Action Start -Runtime $runtime
& .\scripts\Start-OwnerReview.ps1 -Action Refresh -Runtime $candidate -RollbackRuntime $previous
Invoke-RestMethod http://127.0.0.1:8010/api/v1/build
```

Use the verified runtime directories for the parameters. Refresh requires the
running application's previous verified wheel before it signals shutdown.
The tool checks the owner workspace database and artifact identities before
and after the switch. Recovery switches application runtimes using the same
workspace in place. A missing workspace, unknown listener or stale record
requires inspection.
