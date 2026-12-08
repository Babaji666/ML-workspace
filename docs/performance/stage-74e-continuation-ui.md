# Stage 7.4e interface remediation designs

Owner review at checkpoint 8717dd2. These designs follow the installed ML Workspace dashboard and use the supplied images as structural references.

## Current interface and reference verification

There was no pre-existing MLW listener. The accepted installed dashboard was served on loopback against a disposable workspace, then inspected in Chromium at 1366 × 900 light and 360 × 900 dark. The real Decision tree Artifacts and Playground rendered without horizontal document overflow. Artifacts showed short digests and per-item actions. The Playground rendered 13 dynamic fields. This observation covers those views only. The later implementation gate includes real browser zoom and manual assistive-technology testing.

| Available reference | Baseline retained |
| --- | --- |
| [frontend/src](../../frontend/src/) | DM Sans, existing cards, spacing, status, buttons and navigation |
| [Dashboard guide](../dashboard.md) | Evidence terminology, exact values, recorded and computed results |
| [Theme contrast review](../theme-contrast-review.md) | Existing focus and control tokens across themes and widths |
| [Navigation proposal](../navigation-proposal.md) | Connected run, experiment and dataset context. Global redesign stays open |
| [Model Playground images](../images/model-playground/) | Ordinary and full-page layouts, result layout |
| [Playground qualification images](../images/playground-qualification/) | Sample recovery and separate receipt and recorded evidence |
| [Stage 7.4e images](../images/stage-74e/) | Mobile artifact rows and existing DOM pagination |

[Run Detail](../../frontend/src/runs/RunDetail.tsx) requests full detail on every tab. [Artifacts](../../frontend/src/runs/Artifacts.tsx) fetches all entries through it and mounts up to 50. Offset is component-local. The full digest in a tooltip is difficult to discover or copy by keyboard. [Model Playground](../../frontend/src/runs/ModelPlayground.tsx) keeps raw field strings and request generations, and can focus its first invalid field. It lacks a field jump and multi-error summary. The synthetic 256-field fixture recorded 204 Tab presses to reach its distant field.

Reuse [Card, Notice, Copy and run styles](../../frontend/src/runs/presentation.tsx), [Icon, Pager and useData](../../frontend/src/shared.tsx), [PredictionPager and probability disclosures](../../frontend/src/runs/PredictionEvidence.tsx), [focus helpers](../../frontend/src/focus.ts) and [theme tokens](../../frontend/src/theme.css). Reuse the command palette's existing combobox conventions in the form. Preserve the palette and sidebar. Keep exact timestamps, IDs, digests and receipts behind labeled disclosures.

## R2.3 Artifact management

Desktop hierarchy and wireframe.

~~~text
Run explorer / Experiment / Run
Decision tree · completed         Verify evidence · Copy run ID · Compare
Parent and data provenance        ▸ Run identity
Overview · Configuration · Lineage · Charts · Predictions · Playground · Artifacts · Logs
Saved artifacts                                       [Refresh artifacts]
10,007 registered files
Name                        Size       SHA-256           Actions
manifest.json               1.3 KiB    ▸ Show digest     Preview · Download
model.pkl                   2.2 KiB    ▸ Show digest     Download
…
51–100 of 10,007                               Previous · Next
~~~

Mobile hierarchy and wireframe. Keep one accessible document order and a stacked row presentation.

~~~text
[Menu] ML Workspace              [Theme]
Run detail · Decision tree
▸ Identity   [Run actions]     [Current tab: Artifacts]
Saved artifacts                [Refresh]
10,007 registered files
manifest.json · 1.3 KiB
▸ SHA-256          [Preview] [Download]
[Inline text preview and close when opened]
51–100 of 10,007
[Previous]                          [Next]
~~~

App shell → Run Detail → run provenance and contextual actions → eight tabs → artifact card → exact count, refresh, bounded rows, per-row disclosures and verified actions → range and pager. Use existing button and label styles. Show full hashes in selectable disclosures with a named Copy action. The sample sizes/counts are illustrative. Render only registered response data. Model pickle files retain download only; previews remain limited to the existing supported text extensions and 256 KiB.

### API and interface dependencies

~~~text
run URL → compact run metadata → tab identity
                   ├→ context links to experiment, dataset, parent and comparison
                   ├→ active evidence/analysis endpoint
                   └→ artifact page for exact run ID and offset
                                → requested verified content for that run + name
~~~

- Add opt-in **GET /api/v1/runs/{id}/detail?artifact_view=compact**. Keep the existing full detail, SDK, and existing **GET /runs/{id}** unchanged. The distinct typed compact body contains shared run/section fields, exact artifact_count and artifact_references selected using a server-owned allowlist of named evidence roles. Compact SQL must project only those names and must not materialize the unrelated rows. Retain present manifest, split, source, reproduction and model evidence checks. Run-scoped identifiers and trusted role mapping control content. Clients cannot pass arbitrary artifact names or expansions. If unrelated metrics or parameters alone threaten sizing, measure them separately and review an additive tab-local projection. Keep exact values; never silently truncate or fall back to full detail.
- Add **GET /api/v1/runs/{id}/artifacts?offset=0&limit=50** alongside POST. Return items with name, digest, size_bytes and the existing total, offset, limit envelope. Use default 50, maximum 100. Bounded integer validation, deterministic existing name order, exact count and page from one read snapshot. Missing run is 404, invalid bounds 422; present storage errors retain their status. A past-tail page returns its true total and an empty range; the dashboard canonicalizes back to the last valid page once. Preview and download use the existing content endpoint plus its run ownership and full digest verification. No search, filter, arbitrary preview type or sort is proposed.
- Explicitly distinguish registered metadata from verified download content. Refresh rereads the requested page and updates count/range. Close or reverify an open preview if its identity changes. Never infer content validity from a list response.

| Tab | Compact or existing API data | State and recovery |
| --- | --- | --- |
| Overview | Metrics/units, dataset provenance, source, manifest and split, reproduction and model capability | Shell loading. Keep missing metrics, missing evidence and integrity distinct. Verify refreshes the run |
| Configuration | Recorded parameters, preprocessing, target, features, seed and environment from verified manifest | Preserve unrecorded fields and verification errors, retain full value access |
| Lineage | Parent, dataset, split, recorded configuration/metrics and child API, selected source and model references | Bounded children and exact count; output count links to same-run Artifacts. Keep independent empty/error/refresh |
| Charts | Metrics and units, named history size and content endpoint | Fetch verified history on demand. Show absent, oversize or invalid history and retain supported aggregate chart fallback |
| Predictions | Run ID; existing summary, filters and validation row detail | Preserve recorded-only, unavailable, integrity, retry and refresh states |
| Playground | Run ID; current metadata, sample, prediction and receipt routes | Preserve available, historical absence, unsupported/unqualified, mismatch and corruption states with current sample recovery |
| Artifacts | Exact count/page and verified single-content request | Page loading, confirmed zero, retry, refresh and independent preview failures |
| Logs | Run ID; existing paged logs | Existing loading/empty/error states; retry the log page |

Use hash routes such as **#/runs/{id}?tab=artifacts&artifact_offset=50**. Next/Previous create history entries; correcting an invalid offset replaces the current entry without a feedback loop. Browser Back and Forward restore run, tab and requested page. Keep the artifact URL available when moving among sibling tabs in the same run session. Preserve dataset, experiment and comparison links with their entity IDs. Scope any change to main.tsx hash-driven focus so same-run paging does not reset the entire screen to the top. Retain navigation focus for actual route changes.

Keep pager buttons mounted during loading, maintain focus when possible and announce only the settled range/total. Restore focus to the named Preview button after closing; on page or run change abort stale work and restore a surviving page control or section heading. Text previews stay non-executable and keyboard scrollable. For failure show a recovery action and clearly identify any retained stale page. Do not pass stale identity to preview or download. Mobile keeps exact strings accessible without crowding the row or causing horizontal page overflow.

### Verification order and criteria

1. Write failing tests for eight-tab payload/evidence parity, large compact projection SQL rows and bytes, same-snapshot count/order, offset validation, ownership and corruption. Repeat legacy full detail/SDK, historical absence, and old/new content routes on fixture copies. Guard against a hidden full-detail fetch and prefetch of unrelated blob bytes.
2. Implement the additive projection/read API, then tab migration, URL state and accessible pagination. Require zero unrelated entries and ≤32 KiB compact response with 10,000 extras. Require exact counts and stable ordering, 50 default and 100 maximum, and unchanged Explorer four-query cap.
3. Verify keyboard, zoom and abort through refresh, preview, delayed paging, tab switches and Back/Forward. Test both themes at 1366 and 360, actual 200% browser zoom, axe and a human screen-reader journey. Collect desktop/mobile ordinary before/after viewports in both themes after separately approved implementation. Measure three matched page-ready and bytes blocks. Use same-host accepted repeatability for small-run overhead; measure transport improvement separately from DOM mount count.

## R2.4 Playground feature navigation

~~~text
Desktop
Model Playground · availability          ▸ Model identity
[Recorded validation sample ▾]
Model inputs · feature count
[Find and jump to a feature]
[Error summary and linked errors when applicable]
Field A [input]                   Field B [input]
Recorded range / warning          Recorded range / inline error
... same ordered, mounted feature collection ...
[Predict] [Reset]
Computed result ▸ Exact values ▸ Receipt   Recorded result ▸ Validation reference

Mobile
Model Playground                 ▸ Model identity
[Recorded validation sample ▾]
Model inputs · feature count → [Find a feature]
[Error summary if needed]
Field A [input] · range / warning
Field B [input] · range / warning
…
[Predict] [Reset]
Computed result ▸ Receipt
Recorded result ▸ Validation reference
~~~

Run Detail → Playground identity/availability → recorded sample selector → Model inputs Card → jump control, count and linked errors → original ordered field collection → Predict and Reset → computed output + ephemeral receipt → separate recorded validation result. Reuse the existing select, Notice, inline field styles and exact probability disclosures. Render a local combobox with labeled input and popup, active descendant, bounded visible matches and a unique identifier derived from feature name/ordinal. Search label and actual metadata name, including duplicate-label disambiguation. Preserve mounted order, keyboard navigation and native browser find. Keep a useful no-match message and Escape closes the popup. Error summary and per-field errors communicate in text and associate with aria-describedby and aria-invalid. Focus the actual field and check sticky header clearance.

~~~text
run → verified model metadata → ordered input names, count and descriptive ranges
          ↓
verified validation row → committed sample identity + in-memory draft strings
          ↓
search choice or error link → focus the existing input; same strings and order
          ↓
explicit Predict → exact binary64 + model/evaluator identity → validated receipt
          ↓
computed output on matching submission, separate from recorded validation result
~~~

Keep the existing **GET /playground** metadata route and **GET /predictions/{row_index}** recorded row route and **POST /playground/predict** under the run context,. Derive count, labels, range descriptions, class identities and results from current responses. Search and focus make no requests. The form never qualifies an unsupported adapter/output or suggests confidence from training ranges. Range warnings describe the observed training interval. Preserve exact raw strings through keyboard moves, signed zero and binary64 across submit/reset, and verify receipt identities as today. Result invalidation remains immediate on edits or identity change. Pending sample replacements preserve existing edit guards; failed replacements keep prior sample and edits and offer retry. Handle initial verification, historical absence, unsupported/logistic, integrity, failed sample, invalid fields, computing, overload and stale response distinctively.

A keyboard action is a deliberate interaction. Text entry is one interaction, with its literal keystrokes recorded separately. Begin at the Model inputs entry point immediately before the jump control. Tab to search, type an exact visible label or disambiguating feature name, optionally ArrowDown, then Enter to focus the actual field. This is four actions at most. The same route can find a named distant invalid field. After submission with multiple errors, focus the linked summary and let users Tab to or jump directly to a field; preserve existing direct focus for a single error. End with a real scroll into view, including at 200% zoom. Never reorder or normalize inputs as a side effect.

Write failing journeys first for 13-, 64- and 256-field fixtures, duplicate names/labels, no matches, late errors, focus restoration, rapid model changes, pending sample replacement and signed-zero receipts. Synthetic forms test the UI alone. Require at most five keyboard actions for a named field or error, zero extra network traffic for navigation, exact drafts and receipts, stable focus and no additional mounts proportional to query results. Compare search-to-focus, keystroke-to-frame and retained DOM/JS heap across repeated matched blocks. Run light/dark desktop/mobile, real 200% zoom, axe and human screen reader. Collect actual ordinary before/after screenshots at 360 and 1366 in both themes following separately approved implementation.

## R2.5 Workload status and connected navigation

~~~text
Dataset version → [Request profile]
       ├→ related datasets and runs (stay navigable)
       └→ waiting for trusted reply → verified result OR named failure/retry
~~~

On desktop keep the state beside the existing action in the Dataset Card. At mobile stack action, status and results. Use an indeterminate “Waiting for dataset profile…” while the request is pending. An active processing label or busy state requires that the approved backend contract report the corresponding status. Show retry after a retryable failure using the same dataset version. Indicate explicit cancellation only if authoritative backend semantics support it. Leaving the view may end the browser wait while admitted work still runs. Queue position, percentages and cancellation success require genuine backend evidence. Keep verification and recovery intact. R2.5a outcomes determine whether a production UX change is warranted.

All later production work starts with failing regressions, scientific, security, concurrency and historical rc6 checks, workspace integrity, complete Python and Playwright, theme/zoom/accessibility, controlled performance, Ruff/Prettier/TypeScript/build, dependency checks and installed-wheel verification. Stress or destructive cases use disposable workspaces. Global navigation and command palette remain open as separate work.

## Review boundaries and affected files

R2.3 likely touches src/ml_workspace/api.py, discovery.py and service.py within that package, plus the existing API documentation and discovery tests. Reuse the existing server-side artifact_names projection in WorkspaceService.run where it preserves independent bindings. Add a compact serializer and artifact page reader so callers needing the legacy full response keep their current entry point. In the dashboard, work is scoped to RunDetail, Artifacts, run types/styles, and the smallest hash-route/focus change in main.tsx and its browser tests. Shipping the additive API and migrating dashboard requests should be separately reviewable changes.

R2.4 work is scoped to ModelPlayground, its style and browser tests, with an optional feature-jump child when it keeps the existing data/state lifecycle clearer. Use stable run/model identity as today. Keep calculations, API and data model out of the search and focus layer. Split client and server validation outcomes when adding the error summary. Count a malformed feature locally only under the existing input grammar; preserve the exact server gate.

R2.5 viewport structure once a policy has explicit backend support.

~~~text
Desktop: Dataset library / Exact version     [Refresh profile]
         Profile card → actual state / result → retry if supported
         [Dataset lineage] [Runs using this version]
Mobile:  Dataset version · provenance
         [Refresh profile]
         Actual state / result
         [Retry if retryable]    [Related runs]
~~~

For an accepted request, use one polite state update while the profile loads. On success, replace only the matching version's card and preserve focus. Show the retry control after failure without changing the active version. Keep the status and related links keyboard reachable during a long wait. Test navigating away and back, refresh at overload, reduced motion, high contrast, real zoom, and no stale result under a different version. A measured backend outcome must back every visible state.

Review decisions are approval of the compact/table contract and canonical URL details, approval of combobox and summary focus behavior, and a separate scheduling decision after qualification. Implement R2.3 and R2.4 behind their explicit approval gates and in independent implementation commits. An initial estimate is 2–3 engineering days for projection/pagination and browser qualification, 1–2 days for large-form usability plus accessibility testing, with human testing and independent installation scheduled separately.

### Compact representation example

~~~json
{
  "run": {"id": "run-id", "experiment_id": "experiment-id", "status": "COMPLETED"},
  "artifact_count": 10007,
  "artifact_references": {
    "metric_history": {"name": "metric-history.json", "digest": "<sha256>", "size_bytes": 1400}
  }
}
~~~

Fields shown here illustrate the new artifact-specific boundary. The reviewed response also carries the shared run fields and any independently verified scientific evidence required by the current tabs. Missing evidence roles are absent and use the separate evidence state rather than standing in for the legacy full list. A page response with total 10,007, offset 10,000 and limit 50 returns the seven actual final entries. A registered digest alone does not make the content previewable. Existing integrity and preview decisions remain authoritative.
