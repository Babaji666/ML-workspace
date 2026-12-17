# Runtime qualification resumption

## S9-001 owner trial

This procedure requires separate approval for a synthetic model run and manual
network reconnection. Use the existing disposable classification environment.
Confirm the installed identity against the retained `8397846` qualification
record. The locally retained classification wheel SHA-256 is
`82b9ca7fb94b9df3bf43af1b2cd53dfdad8043300b21236989d639ce793d4598`.
The current Wi-Fi interface was index 14. Select it by name at trial time since
the index can change. Prepare the Windows Wi-Fi control before the trial. Leave
the adapter enabled and disconnect from the network. Leave Ethernet, WSL and
other network paths disconnected for the trial. Use synthetic prompts only.

```powershell
Set-Location 'C:\AI\Projects\PERSONAL\ml-workspace\work\stage-7'
$mlwTrialPython = (Resolve-Path '.cache/stage9-classification/runtime/Scripts/python.exe').Path
$mlwTrialModels = (Resolve-Path (Join-Path $env:USERPROFILE '.ollama/models')).Path
$mlwAdapter = Get-NetAdapter -Physical -Name 'Wi-Fi' -ErrorAction Stop
& $mlwTrialPython -I scripts/qualify_lab_candidate.py --measure --expected-path full --expected-verdict offline-ready
if ($LASTEXITCODE -ne 0) { throw 'Offline readiness unconfirmed. Do not start the trial.' }
$mlwTrialRoot = Join-Path (Resolve-Path '.cache').Path ('stage9-reconnect-' + [guid]::NewGuid().ToString('N'))
& $mlwTrialPython -I scripts/qualify_lab_candidate.py --reconnect --physical-interface-index $mlwAdapter.ifIndex --models-dir $mlwTrialModels --output-dir $mlwTrialRoot
$mlwTrialExit = $LASTEXITCODE
Write-Host "Exit $mlwTrialExit. Results at $mlwTrialRoot"
```

Restore only the selected Wi-Fi connection at the console cue **Now reconnect
Wi-Fi or Ethernet manually**. The harness emits it after first streamed text.
If the cue never appears, leave the link disconnected until the harness exits
or is cancelled. Preserve the complete results folder and use the existing
[owned-tree recovery procedure](../llm-laboratory.md#remaining-owner-qualification-after-accepted-evidence)
if interrupted. Review the same-run physical bracket, guard detection, saved
partial output, confirmed tree exit, reservation release and listener cleanup.
The conservative upper bounds remain 1 s detection, 3 s from detection to exit,
and 4 s total. Early completion or an uncorrelated transition is inconclusive.

```powershell
if (Test-Path -LiteralPath (Join-Path $mlwTrialRoot 'operations.json')) {
    & $mlwTrialPython -I scripts/qualify_lab_candidate.py --recover $mlwTrialRoot
    if ($LASTEXITCODE -ne 0) { throw 'Owned runtime exit unconfirmed.' }
}
```

The connected control returned 120/120 early `default_route` rejections
with 0.90 ms p95. The standalone observer classified eight static samples
as up on Wi-Fi index 14. All 58 installed application package files matched
the retained wheel. The focused observer, offline and Windows process-limit
suite passed 36 tests. These results verify the connected controls and
installed identity. Offline readiness, physical timing and enforceable
containment remain unmeasured in this resumption. The historical 94.25 ms
observer rehearsal and separate 16 ms process-exit observation still cannot
be combined into one qualifying run. Raw evidence is in
`.cache/stage9-resumption/`.

## Enforceable isolation

The local Windows Home installation reports Virtual Machine Platform and a
running `vmcompute`. The Hyper-V management namespace was unavailable, and
Docker's service was stopped. There was no identified ready, qualified guest.
WSL and Docker installation alone provide no positive containment evidence.
Use an already provisioned, separately approved isolated host or guest if the
owner can supply one. Prove inert filesystem, native egress and broker controls
before the expensive model and shared-admission trial. See the
[qualification order and Stage 11 prerequisites](stage10d-qualification.md).

## Independent Stage 10D operator entry point

Follow the [reviewer-controlled freeze](stage10d-qualification.md#reviewer-controlled-run).
The minimal callable below goes in the reviewer's private driver, after it has
constructed a disposable installed API client. The private driver owns the
pinned requests, per-case authorization callbacks and raw result destination.
Run it under the reviewed installed environment with Python isolated mode.

```python
import json
import sys

# Point at the exact reviewed checkout for qualification-only helpers.
sys.path.append(str(reviewed_checkout))
from scripts.stage10d_capture import capture_case

with result_path.open("x", encoding="utf-8") as output:
    for case_id, request, authorize in frozen_cases:
        receipt = capture_case(disposable_client, request, authorize=authorize)
        output.write(json.dumps({"case_id": case_id, **receipt}) + "\n")
```

The capture produces raw observations and citation audits. Apply the frozen
claim, ranking, role and packing judgments separately. Keep the case material
and results outside the development checkout. The Stage 11 plan can be prepared
in parallel. Implementation remains behind the existing Stage 9, Stage 10 and
owner plan-approval boundaries.
