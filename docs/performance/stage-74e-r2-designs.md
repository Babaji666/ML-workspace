# Stage 7.4e R2.3–R2.5 design review

The following designs require separate owner decisions. They use the accepted R1 workload definitions and retain schema 5 and existing full-detail contracts.

## R2.3 Compact Run Detail and artifact pages

### Dependencies by tab

All eight tabs currently mount the shared Run Detail shell, which requests the full detail record. The shell needs run identity, exact timestamp, experiment, status, model label inputs, parent/reproduction identity and the run capability flags used by rerun and compare actions. It does not use the entire artifact list.

| Tab | Fields and subsequent requests |
| --- | --- |
| Overview | Metrics and units, manifest, split counts, evidence issue, reproduction values and errors, dataset version/provenance, parent and runner eligibility. Current model-file presence comes from the named `model.pkl` reference. |
| Configuration | Recorded parameters and the supported manifest fields for seed, preprocessing, model, features, target and environment. It uses the evidence notice when manifest data is unavailable. |
| Lineage | Dataset identity, exact run/parent identities, parameters, manifest, split counts, metrics, reproduction evidence and the first 25 child references with exact child count. Uses named `model.pkl`, `split.json` and the run's `train.py` or `reproduce.py`. The remaining artifact names are currently grouped in the output node. Replace that list with the exact count and a link to the artifact page in the same run. |
| Charts | Model/run label, metrics and metric units, named `metric-history.json` reference and its size. The plot fetches that artifact by verified existing URL when present and within the chart limit. |
| Predictions | Run ID and the shell context. Validation rows and details already come from the prediction endpoints. |
| Playground | Run ID and shell context. Qualified metadata, ordered fields, computed predictions and validation samples already have separate requests. |
| Artifacts | Run ID, exact total and ordered page of artifact name, digest and byte count. Preview and download use the current verified artifact content route. |
| Logs | Run ID and shell context. Logs already fetch pages from the run logs endpoint. |

### Proposed additive contract

- Add an opt-in `GET /api/v1/runs/{id}/detail?artifact_view=compact` representation with the same shared non-artifact fields, exact `artifact_count` and explicitly requested named references for the default tabs. Use a separate typed response for compact details so an absent reference can never masquerade as an empty legacy artifacts list.
- Add `GET /api/v1/runs/{id}/artifacts?offset=0&limit=50` returning the existing pagination envelope. The default is 50 and the proposed maximum is 100. This is a separate method from the existing upload route at the same path. Preserve the existing content route with the artifact name segment.
- Select artifact registration metadata by run and name using existing indexes. Compute the exact count and page in one short read transaction. Use the legacy artifact-name ordering and zero-based offsets. A page point-in-time is consistent within a request. For live runs, refresh may change later pages, so the UI should make refresh visible and clamp removed offsets. Completed historical state is immutable. Do not fetch unrelated blob bytes to construct either response.
- Compact and full detail share the same evidence verification. Select the bounded manifest, split, source and reproduction dependencies internally and keep all current integrity, eligibility and error distinctions. Extension adapters supply their named evidence roles through trusted metadata. UI artifact references remain properties of the run or its evidence record, with artifact ownership enforced by the server.
- Keep artifact pagination state in the run URL so Back and return-to-artifacts preserve context. Clear stale requests on run/tab changes. Keep page controls in the DOM, announce loaded range, restore focus after a preview closes, and make retry and empty states distinguishable. Retain digest display and verified preview/download URLs.

### Implementation and acceptance

Start with a red payload regression that instruments DB rows and network bytes across all eight tabs. Add separate cases for absent or damaged evidence, legacy run paths, out-of-range offsets, 10,000 extras, concurrent artifact additions, and stable ordering. Validate the compact stress fixture at **32 KiB or less** with zero unrelated entries and a 50-item default. Exercise exact evidence identity, keyboard navigation, mobile paging, browser Back, preview cancellation and older clients. Then implement the additive API and migrate one tab at a time. A separate opt-in route is an alternative if query variants complicate generated clients. Decision needed on representation and API naming, plus the compact reference inventory and live-run paging behavior.

## R2.4 Accessible navigation in large feature forms

Keep the existing form, model-defined field order and field-level labels. Place a searchable jump control near the start of the input area. It searches verified labels and names in metadata order with screen-reader instructions and a visible result count. A semantic select or combobox with a small visible result group can support the existing focus model. A result moves focus to the associated input and scrolls it into view below any fixed headers. A keyboard path is Tab to search, type the label, select the matching result if necessary, and Enter.

On validation failure, expose a focusable error summary with links to invalid inputs. The links move focus directly and retain other field text. Show the error count and announce changes without announcing every edited keystroke. Associate the same error message with the individual input. Keep the visible submit behavior and the current individual field focus as a fallback when only one error exists. Show the named focused field without collapsing section context.

Field navigation must never coerce user input, open a different run or reset values. Keep exact binary64 conversion and signed zero handling at the current submission boundary. A replaced model or new recorded sample may still invalidate inputs through the existing lifecycle. Preserve the distinction between edited computation inputs and recorded validation evidence. Avoid virtualized inputs until a separate review proves that mounted focus, HTML form semantics and browser find remain usable.

Write tests for the 13-, 64- and 256-field fixtures. Require a discoverable target or error in at most **five keyboard actions** after entering inputs, with other edits and focus retained. Test a corrected signed-zero field, duplicate display labels, server error mapping, sample replacement, reset, both themes, mobile, browser zoom and screen-reader behavior. This work also needs a decision on whether navigation state should appear in the URL. Workspace-wide sidebar redesign remains separate.

## R2.5 Conditional workload scheduling experiment

The first comparison remains the approved exact per-cell optimization with the current production scheduler. If mixed Explorer misses its target afterward, compare the following under a separately approved measurement phase. Keep the accepted power-mode bands separate.

| Alternative | What it tests | Risks and required decisions |
| --- | --- | --- |
| Bounded admission before the worker | Admit one active profile, with an explicitly bounded pending queue or immediate rejection. See whether limiting concurrent CPU-heavy work improves interactive requests. | Queued wait, response code and retry behavior are public policy decisions. Cancellation before dispatch should remove the queued job. Release capacity after actual exit for running jobs. Report both jobs' completion or documented rejections so the test cannot hide starvation. |
| Dedicated bounded thread lane | Separate profile admission from interactive worker tokens while retaining the same process and evidence access. | R1 sampled no sustained default limiter queue. Threads still share Python execution, so this may yield little improvement. Account for total threads and memory rather than moving the measurement to a different queue. |
| Isolated CPU process | Run bounded profiling on a separate Python interpreter and return the result only after full verification. | Startup, memory, Windows packaging, read-handle ownership, cancellation semantics, error mapping and result-size bounds need qualification. Keep database writes and workspace ownership in the existing process. Do not turn profiling into a new task-specific infrastructure dependency. |

For every candidate, run idle, one-profile, two-profile, profile-plus-import and canceled/failed cells. Record Explorer p95, admitted and rejected counts, per-job completion, throughput, CPU, queue state, start delay, event-loop lag, private bytes and post-idle resources. Require matched baseline completion and no starvation. The target is **Explorer p95 at or below 100 ms** during the specified two-profile workload with a clearly approved admission policy. Preserve input and result contracts, evidence verification and resource cleanup. The owner must separately approve the scheduling policy, its public behavior and any process boundary.
