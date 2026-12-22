# LLM Laboratory development candidate

## Objective 2 — trusted local generation

Open the development shortcut and choose LLM Laboratory, then select
`qwen2.5:0.5b`. Enter an input prompt, optionally configure a system prompt,
seed and generation settings, and choose **Run inference**. Use **Cancel
generation** to stop. Closing the page detaches the observer. Open the
experiment from history to resume observation or inspect saved results.
Select two records for side-by-side review. The generic run status groups
unsuccessful outcomes under FAILED. History labels these incomplete until
the selected evidence supplies the exact outcome.

The approved Windows development launcher opts into `MLW_TRUSTED_OLLAMA=1`
for the pinned development wheel. A regular installation defaults to disabled.
This profile trusts the verified Ollama 0.40.25 binary and approved Q4_K_M
model. It checks executable and layer hashes before execution, filters the
child environment, requires local-only startup confirmation and checks
runtime identity and quantization. It allows ordinary internet connectivity.
Cloud features are disabled by configuration. This relies on trusted software
behavior and provides no OS-level egress guarantee. Keep prompts suitable
for local persistence. Generated answers can contain factual errors.

S9-001 and S9-002 retain their original scope and open status. The physical
transition and enforced network isolation requirements apply to those
historical profiles. The trusted profile retains the limits described below.

## Historical restricted qualification

The dashboard provides prompt configuration, an advisory pattern inspector,
streaming output, experiment history, two-run comparison and reference-answer
evaluation. **Qualification stopped on 2026-12-10.** All procedures below are
historical evidence, with no further execution authorized. Offline model checks
passed within their tested scope. Physical reconnection remains unresolved.
The restricted native online allowlist stays empty.
See the [stopping checkpoint](checkpoints.md#stage-9-stopping-checkpoint). No automatic model installation
or downloads are part of the workflow.

## Read the readiness panel

Model discovery reports local inventory. Runtime access and the selected
model's qualification are separate, with explicit unknown or unavailable
states. The panel shows any required offline verification and whether the
page can submit a request. The server decides resource admission on request.

## Evidence and limits

- Schema 5 stores an actual CSV prompt dataset linked to the experiment run.
  Exact system prompts, inputs, references, order and whitespace remain in the
  snapshot. Only system and input text go to the runtime.
- The language-generation artifact keeps case status, output, expected prompt
  digest, model and runtime observations, sent options and measurements. The
  recorded options are what ML Workspace sent. They do not imply the runtime
  independently attested every setting or model byte. A seed records a replay
  input and does not establish deterministic output.
- Exact matching compares text verbatim. Normalized matching applies Unicode
  NFC, case folding and whitespace collapse. The denominator distinguishes
  requested references from cases actually evaluated. Matching does not measure
  factual accuracy or general answer quality.
- First-text latency is based on the first observed nonempty text frame.
  Throughput uses the runtime's output-token count and generation duration.
  Missing observations stay unavailable.
- One generation or Studio training job may hold the shared admission slot, with
  no wait queue. A generation is limited to 25 cases, 180 seconds total,
  30-second runtime read inactivity, 16 KiB per prompt pair, 4,096 context tokens,
  1,024 output tokens, 64 KiB per runtime frame and bounded 1 MiB stream and
  request bodies. A named Windows Job Object bounds the dedicated tree to eight
  processes and 12 GiB of host commit. This is a provisional CPU-memory boundary,
  not a GPU memory cap.
- The runtime listens on 127.0.0.1:11439, disables cloud access and pruning in
  its own process environment, declines redirects and uses temporary settings.
  The app verifies listener executable and Job Object membership before use.
  Browser disconnect detaches the observer. Explicit cancellation targets the
  owned job, and an unconfirmed exit retains the durable shared reservation.
- The inspector matches a small set of local text patterns. Its findings are
  advisory and can include misses or false positives. Generated content is
  plain text and has no tool permissions. Stage 10 can reuse the inspector and
  evidence identities, with authorization kept separate from detection.

## Network-isolated Windows qualification

The owner-downloaded Qwen2.5 0.5B Q4_K_M is complete in
`%USERPROFILE%\.ollama\models`. The configured `C:\AI\Ollama\models` store
remains separate. The 397,807,936-byte weight blob and all referenced blobs
passed SHA-256 verification. Ollama reports registry manifest digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
Ollama 0.40.13 retains the original registry manifest as a verified layer
inside a local wrapper. The wrapper has a distinct digest.

From this checkout in an ordinary PowerShell, verify model provenance,
the dedicated executable, listener and process-tree exit without generation.

```powershell
$stage9Models = Join-Path $env:USERPROFILE '.ollama\models'
.\.stage7-venv\Scripts\python.exe -I scripts\qualify_lab_ollama.py --models-dir $stage9Models
```

For offline inference, use an isolated Windows VM with its virtual NIC
disconnected. Copy the wheel and already verified model files into the
guest. Keep the dashboard and dedicated Ollama runtime together inside the
guest using loopback. Leave the owner host's networking and existing Ollama
service alone. Inspect the guest first and adjust the paths for the guest
installation. The script rejects active physical network links and default
routes before generation and checks them again afterward.

```powershell
Get-NetAdapter | Select-Object Name, Status
Get-NetRoute | Where-Object DestinationPrefix -in '0.0.0.0/0','::/0'
.\.stage7-venv\Scripts\python.exe -I scripts\qualify_lab_ollama.py --models-dir $stage9Models --offline
```

The probe requests CPU-only inference using zero GPU layers, checks model
identity and compares synthetic outcomes against reference text. Review
CPU and host commit, GPU allocation, IPv4/IPv6/DNS isolation, near-boundary
context and lifecycle behavior with a running model before adding any model
to the allowlist. Synthetic observations do not establish numerical
behavior for every possible input. The offline probe qualifies behavior in
the isolated session only. Native owner-dashboard activation also needs
enforced outbound isolation covering the dedicated runtime and its
descendants while allowing loopback.

### Manual offline host qualification

The owner can run the same qualification on this Windows laptop after
manually disconnecting external network links. Save open work first.
Turn off Wi-Fi, unplug Ethernet and disconnect VPNs. If the script lists
a connected virtual or host-only adapter, close its workload and
disconnect that adapter manually before retrying. The isolation check is
deliberately conservative. It refuses connected non-loopback interfaces,
active physical adapters and default routes. It checks again before
every prompt and monitors isolation while the dedicated Job Object runs.
Keep the host disconnected until the script exits.

From any PowerShell window, run the following from the checkout. This
uses the existing development Python environment and installed Qwen
files. No packages or models are downloaded. The temporary execution
policy is scoped to the launched PowerShell process.

```powershell
Set-Location 'C:\AI\Projects\PERSONAL\ml-workspace\work\stage-7'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\qualify_lab_offline.ps1
```

Keep the printed `.cache\stage9-offline-*` directory. It contains
`results.json`, `console.log` and, once Ollama starts, `ollama.log`.
The harness verifies the exact downloaded digest and records synthetic
outputs, streaming frames, first-text latency, reported tokens,
reference comparisons, a conservative boundary and one-byte overflow,
cancellation after text, and recovery. Windows Job Object accounting
records CPU time and peak host commit for the tree. GPU memory is marked
unmeasured. CPU-only options are recorded for review against the runtime
logs. The script does not change adapters, firewall rules, model files,
the owner workspace or the external Ollama server. A successful run is
offline-session evidence only. Native activation still requires an
enforced outbound boundary and loaded-runtime review.

### Proposed native isolation trial

The offline results pass for the observed cases. They do not qualify
native generation while the host is online. Keep the activation
allowlist empty until the policy below passes on the intended host.

Use a dedicated Windows AppContainer identity with no external network
capabilities and a Job Object that forbids breakaway. Verify the
AppContainer SID on Ollama and every runtime descendant. Scope Windows
Filtering Platform rules to that identity rather than the shared
Ollama executable path. Qualify just the loopback paths required by the
local service and runner. Treat any temporary Windows loopback exemption
as trial configuration, with its own removal check. Microsoft documents
such exemptions for debugging and sideloaded cases. Do not make them a
production dependency without qualifying the narrower installed policy.

- **Install for the trial.** With explicit owner authorization and an
  elevated session, record the current relevant filter state. Create a
  disposable identity and authorize narrowly scoped file access to a
  verified runtime and model copy plus private scratch. Record the SID,
  exact filter IDs and any loopback allowance. Keep the existing Ollama
  process and paths outside the trial configuration.
- **Verify before sending prompts.** Inspect effective policy for IPv4
  and IPv6. Using the same restricted launch path, prove that both a
  parent and child cannot open external connections or cause an
  uncached DNS query to leave the host, including through a broker.
  Exercise required loopback calls and verify unrelated host connectivity
  and existing Ollama behavior. Confirm loss or mismatch of policy
  prevents the next prompt. A loopback bind and cloud-disabled setting
  cannot supply this proof on their own.
- **Remove and roll back.** Stop the owned Job Object and confirm exit.
  Remove only the trial's filter IDs, loopback allowance, sandbox
  profile and scoped file permissions. Compare with the pre-trial state.
  Retain the prior verified owner runtime. If the trial does not
  demonstrate isolation and loopback together, generation stays disabled.
- **Qualify the installed wheel.** Once the boundary passes, exercise
  forced deadline and crash/restart under real load, shared Studio
  admission in both directions, and dashboard streaming, persistence,
  history and comparison in disposable workspaces. Measure peak host
  commit and process cleanup. Preserve the Japanese reference mismatch.
  Complete the regression and rollback rehearsal before a live refresh.

### Run the approved temporary isolation trial

Open **PowerShell as administrator under the same Windows account** that
installed Qwen. Keep normal network connectivity on. The script uses
the existing checkout and verified local model, with no downloads.

```powershell
Set-Location 'C:\AI\Projects\PERSONAL\ml-workspace\work\stage-7'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\qualify_lab_isolation.ps1
```

The script creates a unique zero-capability AppContainer and applies
one temporary outbound block scoped to its SID. The outbound block
covers routable IPv4 and IPv6 destinations and preserves loopback.
Trial-only loopback exemptions permit the host, Ollama and its local
runner to communicate. The loopback allowance is not a production
configuration. The trial uses a verified temporary copy of the Qwen
model files and the installed Ollama executable. Port 11439 must be free.

The unconfined host must first reach the IPv4 and IPv6 controls. The DNS
controls use synthetic, cache-bypassed names and a direct UDP resolver
probe. The script sends no prompts to those controls. An unreachable
control, a timeout, or a DNS result other than explicit access denial
fails the test before generation. A denied DNS API call is an observed
result, not proof that every conceivable broker is blocked. If the
trial reaches Qwen, the sole prompt is synthetic and results remain
local. The existing Ollama listener is checked before and after.

Keep the printed results folder, including `results.json`,
`console.log`, `loopback.log` and any `ollama.log`. If interrupted,
wait for the script to exit and run emergency rollback from the same
administrator account with that run's exact rollback file.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\qualify_lab_isolation.ps1 -Rollback 'C:\full\path\to\the\printed\results\rollback.json'
```

The rollback validates the operation and derived SID, then removes only
that run's jobs, rule, loopback exemption, profile and scratch. If no
rollback file was created, the script did not reach policy installation.
Leave existing firewall settings in place. Send the results folder for
review even on a failure. The script cannot activate live generation
or refresh port 8010.

### Observable UDP and DNS evidence preflight

The read-only preflight inventories Pktmon state, the connection-level
audit setting, and native WFP and DNS event schemas. It neither starts
a capture nor changes audit policy. On Windows build 26300 the
unelevated Pktmon status and filter queries returned Access Denied,
and auditpol could not read the subcategory without privilege. The
native event schemas were readable. WFP 5157 exposes process, addresses,
ports and filter runtime ID. DNS Client event 3010 version 1 exposes
the query name and client PID. That schema does not prove a query to
encrypted transport link. The host has twelve DoH catalog entries
with auto-upgrade off. That is inventory evidence only.

For owner review, the read-only administrator preflight is:

```powershell
Set-Location 'C:\AI\Projects\PERSONAL\ml-workspace\work\stage-7'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\inspect_lab_telemetry.ps1
```

The evidence helpers are isolated from the production runtime and
tested with fixtures. The existing isolation harness is unchanged.
There is no command to start elevated telemetry in this checkpoint.
A native collector must be separately qualified before its records
can be fed to the evidence checks.

Use connection-level failure auditing first. If authorized, bracket the
restricted test with two sets of positive UDP controls to explicit
IPv4 and IPv6 endpoints. Verify nonce-matched replies and expected NIC
egress. Measure capture and event volume with controls before proceeding.
Use exact test addresses and ports, and select only the verified egress
components. A proposed initial budget is one 16 MiB ETL, 128-byte packet
snapshots, and a 60-second active observation window. Invalidate a run
on rollover, dropped events, missed control packets or changed interface,
route or resolver settings. These are provisional containment limits,
not measured performance claims.

Brokered DNS requires synthetic query names, uncached controls and an
attributable query-to-transport link. Match the DNS Client query and
client PID, any resolver broker, and the relevant transport decision
and interface view. Do not infer encrypted DNS absence from packet port
alone or query status alone. If the necessary attribution is unavailable
without a broad capture or additional infrastructure, leave the native
gate closed and review offline-only execution separately.

Record audit subcategory values, Pktmon status and named filters before
an approved run. Refuse existing capture sessions. On failure or exit,
stop only the trial capture, remove only the trial's named filters, and
restore the exact changed audit subcategory values. Compare before and
after inventory. Use the existing isolation trial rollback file only for
resources created by that trial. If restoration cannot be verified,
leave generation gated and report the specific residual setting.

### Native trial stopping point and offline-only proposal

The elevated inventory confirms the tools and schemas are available.
The installed DNS Client provider exposes the query, client PID and
interface for encrypted DNS initiation in events 8043 and 8044. Socket
events 60101 and 60102 expose the network tuple and ReferenceContext,
without a query name or client PID. No verified join from a synthetic
query to its exact socket flow on a reused encrypted resolver connection
was established. Global DoH and DoT switches report enabled, while the
known DoH catalog entries have automatic upgrade off. These settings
do not prove the effective transport of an individual query.

Exact Pktmon filters can observe dedicated UDP test flows. They cannot
identify an individual encrypted query inside a shared connection. The
existing package-scoped WFP denial also cannot be assumed to apply to a
different process acting as a broker. A controlled UDP receiver could
verify direct delivery but would not close that attribution gap.
The focused native investigation stops here. It does not supply an
administrator capture command, enable auditing or claim live traffic
qualification. The diagnostic validator now requires a proven
per-request correlation and exact flow for brokered DNS evidence.
No production gate consumes this helper.

Proposed offline-only delivery requires separate owner approval.

1. Start with the verified isolated wheel, model digest and dedicated
   Job Object. Add an explicit, session-local offline Laboratory mode.
   Use the existing manual network-disconnection procedure. Keep the
   ordinary online runtime and the native allowlist disabled.
2. Validate relevant interfaces, routing and resolver state before
   launch and before each generation, monitor state during execution,
   and terminate the owned tree if verification fails. Persist
   unresolved termination state and shared admission across restart.
   Treat reconnect and loss of monitoring as failures. Qualify the
   transition behavior and document any polling and termination window.
   Do not describe this as permanent or continuous online isolation.
3. On a disposable installed wheel and workspace, qualify real-model
   deadline, crash and restart recovery, shared admission in both
   directions, dashboard streaming and evidence persistence, and
   observed resource use. Preserve the earlier Japanese reference
   mismatch and conservative context boundary. Verify rollback and
   await review before any owner-dashboard refresh.

No audit subcategory, packet capture, firewall policy or loopback
exemption was changed. There is no emergency rollback for this review.
Retain the existing trial rollback procedure for earlier trial artifacts.

### Offline-only candidate qualification

The disposable Stage 9 candidate adds explicit offline verification before
generation. The server checks interface, default-route and resolver state at
readiness, before launch and before submitting each prompt. It checks every
250 ms during execution and stops its dedicated Windows Job Object on a
change or a missing observation. Readiness expires after 60 seconds before
start, is tied to the server session, and must be verified again after a run.
A second tab cannot bypass shared admission. A request whose tree exit
cannot be confirmed keeps its durable reservation and requires recovery.
Experiments and comparisons remain accessible with the network connected.

Monitoring cannot enforce outbound isolation or guarantee that data stays
local during reconnection. Use synthetic, non-confidential prompts in the
qualification. Keep the network disconnected until the run reports the
runtime has stopped, except for the explicit synthetic reconnect case.
Disconnect Wi-Fi, unplug Ethernet, and disconnect active VPNs or virtual
network links manually. The harness does not change any network settings.

The following commands use the preinstalled candidate wheel and the
previously verified model folder. They create unique disposable workspaces
and write no owner-dashboard data. Run them in a normal PowerShell session
after review. Allow about a minute for the monitor measurement and keep its
console output. If a command fails, retain the results directory for review.

```powershell
Set-Location 'C:\AI\Projects\PERSONAL\ml-workspace\work\stage-7'
$mlwTrialPython = (Resolve-Path '.cache/stage9-classification/runtime/Scripts/python.exe').Path
$mlwTrialModels = Join-Path $env:USERPROFILE '.ollama\models'
$mlwTrialRoot = Join-Path (Resolve-Path '.cache').Path ('stage9-owner-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $mlwTrialRoot | Out-Null
& $mlwTrialPython -I scripts/qualify_lab_candidate.py --measure --expected-path full --expected-verdict offline-ready |
    Tee-Object -FilePath (Join-Path $mlwTrialRoot 'monitor-offline.json')
if ($LASTEXITCODE -ne 0) { throw 'Offline monitor acceptance failed. Keep the log for review.' }
$observed = Get-Content -Raw (Join-Path $mlwTrialRoot 'monitor-offline.json') | ConvertFrom-Json
if ($observed.observations.Count -ne 1 -or $observed.observations[0].path -ne 'full' -or
    $observed.observations[0].verdict -ne 'offline-ready' -or $observed.seconds -lt 30) {
    throw 'Disconnected monitor measurement is incomplete. Stop for review.'
}
& $mlwTrialPython -I scripts/qualify_lab_candidate.py --models-dir $mlwTrialModels --output-dir (Join-Path $mlwTrialRoot 'inference') --manual-ui |
    Tee-Object -FilePath (Join-Path $mlwTrialRoot 'inference-console.log')
if ($LASTEXITCODE -ne 0) { throw 'Offline inference qualification failed. Keep the results.' }
& $mlwTrialPython -I scripts/qualify_lab_candidate.py --models-dir $mlwTrialModels --output-dir (Join-Path $mlwTrialRoot 'reconnect') --reconnect |
    Tee-Object -FilePath (Join-Path $mlwTrialRoot 'reconnect-console.log')
```

Reconnect only when the last command prints its instruction after a real
streamed fragment. The harness records the independent Windows interface
notification, application detection and confirmed exit. These are observed
timestamps and do not establish the start of every possible outbound
communication. Missing or late notification evidence is inconclusive.
The qualification records observed Job Object CPU and peak host commit at
sample time. These counters do not measure GPU memory.

For emergency recovery, press Ctrl+C and retain the trial folder. The
following commands target only runtime operation IDs recorded by these two
disposable trials. Keep the network disconnected until cleanup completes.
If no operation list exists, the harness had not attempted to start a runtime.

```powershell
foreach ($mlwTrialCase in @('inference', 'reconnect')) {
    $mlwTrialFolder = Join-Path $mlwTrialRoot $mlwTrialCase
    if (Test-Path -LiteralPath (Join-Path $mlwTrialFolder 'operations.json')) {
        & $mlwTrialPython -I scripts/qualify_lab_candidate.py --recover $mlwTrialFolder
        if ($LASTEXITCODE -ne 0) { throw 'Owned runtime exit unconfirmed. Keep the network disconnected.' }
    }
}
```

Native online isolation is still deferred. The native allowlist remains
empty. The candidate requires completed qualification and explicit owner
approval before any refresh of port 8010.

### Remaining owner qualification after accepted evidence

The prior offline monitor, Qwen streaming and saved evidence, comparison,
bidirectional admission, and cancelled tree exit carry forward. The
stop-file harness completed Studio training in 1.75 seconds on installed
wheel 8397846. Its 30-second qualification and 120-second Studio deadlines
are unchanged. The installed-wheel rollback rehearsal returned to 9205ff2
on a disposable workspace, preserved both synthetic datasets and schema 5,
and verified 11 served dashboard files against the candidate installation.

Start with Wi-Fi, Ethernet and active VPN or virtual links disconnected.
Reconnect only after the command prints the instruction during generation.
The harness stops at the first failed check and writes results and logs to
the printed folder. If it fails, retain that folder and use the recovery
command below before reconnecting.

```powershell
Set-Location 'C:\AI\Projects\PERSONAL\ml-workspace\work\stage-7'
$mlwTrialPython = (Resolve-Path '.cache/stage9-classification/runtime/Scripts/python.exe').Path
$mlwTrialModels = Join-Path $env:USERPROFILE '.ollama\models'
$mlwTrialRoot = Join-Path (Resolve-Path '.cache').Path ('stage9-remaining-' + [guid]::NewGuid().ToString('N'))
& $mlwTrialPython -I scripts/qualify_lab_candidate.py --remaining --models-dir $mlwTrialModels --output-dir $mlwTrialRoot
if ($LASTEXITCODE -ne 0) { throw "Qualification stopped. Results at $mlwTrialRoot" }
$mlwTrialRoot
```

Emergency recovery for an interrupted remaining-check run

```powershell
if (Test-Path -LiteralPath (Join-Path $mlwTrialRoot 'operations.json')) {
    & $mlwTrialPython -I scripts/qualify_lab_candidate.py --recover $mlwTrialRoot
    if ($LASTEXITCODE -ne 0) { throw 'Owned runtime exit unconfirmed.' }
}
```

### Reconnection-only owner trial

Use the installed classification wheel. Start offline with WSL disconnected. Leave the selected physical adapter enabled
and disconnect it from its network. Open the Wi-Fi control before running the command. Restore
the link as soon as the harness prints its reconnect cue after real streamed
text. The run uses six synthetic counting cases and keeps the existing
per-case output and total runtime limits.

```powershell
Set-Location 'C:\AI\Projects\PERSONAL\ml-workspace\work\stage-7'
$mlwTrialPython = (Resolve-Path '.cache\stage9-classification\runtime\Scripts\python.exe').Path
$mlwTrialModels = Join-Path $env:USERPROFILE '.ollama\models'
$mlwTrialRoot = Join-Path (Resolve-Path '.cache').Path ('stage9-reconnect-' + [guid]::NewGuid().ToString('N'))
& $mlwTrialPython -I scripts\qualify_lab_candidate.py --reconnect --physical-interface-index 12 --models-dir $mlwTrialModels --output-dir $mlwTrialRoot
$mlwTrialExit = $LASTEXITCODE
Write-Host "Exit $mlwTrialExit. Results at $mlwTrialRoot"
```

The trial requires an independently observed connected IP interface after the
cue and before monitor detection, interrupted state, nonempty partial output
and confirmed process-tree exit. The timing gates remain 1, 3 and 4 seconds.
Natural completion is inconclusive and returns a nonzero exit. Keep the
results folder for review.

The disposable diagnostic server records bounded stream control events,
runtime lifecycle and guard rejection categories. A startup interruption
before the reconnect cue is inconclusive and retains terminal evidence.
A physical pass requires one independently observed interface transition
correlated with an actual connectivity rejection by the installed guard.

The physical observer arms before generation and shares the first-fragment cue.
If the guard detects a change before connectivity is independently verified,
the result is inconclusive. Restore only the selected physical connection at
the cue. Leave WSL disconnected until the trial exits.
