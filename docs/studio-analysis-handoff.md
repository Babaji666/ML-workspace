# Studio-to-analysis workflow checkpoint

Owner-approved bounded slice from fbcaea2. The installed baseline already
passed the successful Studio-to-Compare journey. Two new red tests showed
that the run sidebar offered Prediction Explorer and Model Playground after
failed and cancelled Studio jobs, even while the saved logs correctly showed
the terminal reason. The shortcut list ignored the loaded run's status.

3196a79 passes a presentation flag from the already loaded run detail. For
an unsuccessful Studio run, the sidebar now offers Run logs and Configuration
alongside Lineage and Artifacts. The change preserves other runs' shortcuts
and existing deep-link refusal behavior. It consumes no extra eligibility
request. The failure reason remains the recorded message.

The first installed correction exposed a second defect in scope. Back at
360 px restored the job URL, but focus could stay on the menu toggle or miss
the still-inert main content while the drawer was closing. The stricter
drawer-open Back regression failed on the first installed correction.
46752ac moves destination focus until after render and prevents a delayed
Escape callback from overriding navigation focus. Existing same-record
navigation exceptions remain in place.

## Installed evidence

Clean committed source 46752aca6f2cb3d0c6301679a3f8e5b0f577a046. Offline
wheel SHA-256 7ec772402d0b58f28f23b0af76f8ff57987f107fc9593947252f57bb498ef532.
Sdist SHA-256 167d2aa8bfc305059b3a5d0ef88893e6656cbb86c0d9250ee9c5da46bf99c2ed.
Disposable install reused existing dependencies. 71 package members match
committed source and installed bytes, including 57 unchanged non-static
members compared with the previous wheel. Served assets match. Schema 5
confirmed. TypeScript/Vite, Prettier, scoped fixture Ruff and Git diff
verification passed. Entry bundle 116.29 kB gzip versus 116.19 previously
and the 120 kB ceiling.

Across the measured saved trajectories, the completed job retained exact
ordered comparison and class labels, failed and cancelled jobs retained
exact run and dataset links and one log request each, and Back restored
the saved job and destination focus. Those two unsuccessful-job journeys
made zero evaluation, prediction and Playground requests. The missing
evaluation fixture used a real missing-blob refusal, showed no Compare
action in Studio and retained the direct Playground unsupported recipe
message. No training or inference ran.

The final installed browser set recorded 14 passes and two adjacent palette
failures out of 16. All nine handoff and Studio comparison checks passed.
The narrow drawer-open Back test passed five additional installed repeats.
The loopback test listeners stopped and trial-owned workspace roots were
removed after verification.

The adjacent palette checks did not qualify. Late-result selection timed
out waiting for the palette after Ctrl+K on both the previous and this
installed wheel. Exact-name palette checks also intermittently failed to
observe the three expected initial requests on the prior wheel and failed
on this candidate. The test can press Ctrl+K immediately after navigation
without waiting for the shell. That is a plausible contributor, while the
cause is unresolved. UX-038 retains its earlier scoped evidence and this
new limitation. No palette behavior or assertions were changed.

38 installed Python tests passed across recorded Studio comparison,
API contract and dashboard bundle checks, with the existing Starlette
warning. Evidence in .cache/studio-handoff, including red2.txt,
red-focus.txt, baseline-controls.txt, palette-control.txt and final logs.

## Audit and roadmap

S8-002, UX-017 and S7-009 are partially addressed, with the scoped saved
job diagnostics and Back journey qualified. S8-001 recorded comparison
was reverified. Its remaining Studio rerun, Playground and explanation
eligibility remain separate. Broader contextual navigation, palette and
human accessibility evidence remain open. The supported recorded
classification journey merits no further feature work before Stage 10D
reviewer coordination. S7-014 independent install and student evaluation
can proceed separately. Stages 9, 10 activation and 11 execution keep
their existing qualification dependencies and restrictions. Release and
owner refresh remain held.

Scoped self-review 8.20 to 8.85/10 over 100/100 rubric weight sampled.
Functional 8→9, science 9→9, security 9→9, recovery 7→9, testing 7→8,
architecture 9→9, performance 8→8, compatibility 9→9, UX 7→9 and
documentation 8→9. The main correction was the installed mobile Back
test and focus fix. Deductions include Chromium fixtures only, palette
failures, no service timing measurements, and no human or owner review.

For local rollback, review a revert of this documentation followed by
46752ac and 3196a79, then verify the restored bundled dashboard.
