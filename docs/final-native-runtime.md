# Final native runtime decision

Disposition C. Defer LPAC as the Python execution boundary. The owner accepted
the scoped admission experiment and [R1–R4 findings](native-followup.md) through
056d714. Historical failures and inconclusive results stand. The
[frozen diagnostic method](../scripts/lpac/final-protocol.md) preceded execution.
Evidence is in ignored .cache/native3. No runtime gate advanced.

## D1 — Failure attribution

On Windows Home build 26300, matched probes called Windows APIs inside the
verified worker. WPR was installed and idle. The shell ran at medium integrity.
No approved installed debugger providing a child-only call trace was found.
A host-wide ETW session could collect unrelated owner activity and was outside
the process-scoped approval. API results provide the following differential.

* **Failed Winsock startup.** Six LPAC probes reproduced 10107. KEY_READ and
  KEY_QUERY_VALUE opens returned access denied at
  HKLM\SYSTEM\CurrentControlSet\Services\WinSock2\Parameters and its
  Protocol_Catalog9 subkey. WSCEnumProtocols buffer sizing returned error 8
  and zero bytes. Ordinary controls returned 10055 and requested 8792 bytes,
  started Winsock and delivered every expected local message. The key denials
  are attributed. Their causal role in WSAStartup remains unverified. IPv4,
  IPv6 and direct or brokered DNS enforcement remain inconclusive.
* **Failed Python startup.** All six LPAC interpreter attempts exited with
  0xC0000022. Staged python312.dll opened for read and execute, mapped via
  SEC_IMAGE and loaded with DONT_RESOLVE_DLL_REFERENCES in every diagnostic
  sample. Normal dependency-resolving LoadLibraryExW returned access denied.
  Independent loads of version.dll, bcrypt.dll, vcruntime140.dll and
  ws2_32.dll succeeded. The failure lies in the additional loader work or
  initialization. The exact denied file, dependency or initialization call
  remains unresolved. Ordinary staged interpreter and numerical controls passed.
  There is no verified narrow permission correction.

## D2 — Resource enforcement

The final run collected 39 trials. Eight busy threads ran for ten seconds on
16 logical CPUs. GetProcessTimes and Job accounting agreed at the reported
resolution and used actual work elapsed time. Uncapped demand was
49.77–49.83%. Capped ordinary was 25.14–26.43% and LPAC 24.28–25.46%.
All six pass the frozen 27% observation criterion with 25% configured.
This establishes sustained behavior for this window. The earlier two-second
failures remain, and transient bounds are unqualified.

The process-only memory criterion passed. Each memory case held and touched
32 MiB, then Windows rejected the 128 MiB request with 1455. Across the six
aggregate-only samples, sole live worker private commit was about 33 MiB
and identical immediately before and after rejection. Job peak was around
161 MiB, closely matching current commit plus the rejected 128 MiB request.
This supports rejected-attempt accounting, with no sustained excess observed.
No independent continuous Job current-commit trace was available to exclude
transients. The 64 MiB aggregate peak criterion still fails. Broader aggregate
enforcement remains inconclusive. Raw observations are in final.log and stats.txt.

## D3 — Admission

The signed historical ledger freed an active slot before the fix. A separate
durable digest witness now detects ledger-only rollback. Reinitializing a
missing ledger with the witness present also failed closed after a separate
regression and correction. The authority updates the witness under the
SQLite writer lock before committing the ledger, so a process cut between
those writes strands capacity. Joint rollback of the ledger and trusted witness
and automatic repair of split state remain unqualified.

The surviving authority can reopen a process using PID and creation time.
It releases a bound slot only after matching the process and observing a
signalled handle. A test observer retained a Windows process handle in the
positive case, while recovery acquired its own. When the process object could
no longer be opened, the reservation stayed blocked. A synthetic mismatched
creation time with the same PID was rejected. Actual PID reuse was unmeasured.
Pre-bind losses, live or missing ownership evidence and unsigned publication
retain capacity. Publication cuts before witness advance permit authenticated
retry. The cut after witness advance fails closed. No reboot and no test of
power-loss durability. Production admission remains experimental.

## D4 — Next approval

Approve one offline inert test of the installed Docker Desktop Linux backend.
Permit temporary startup in a controlled offline session, local image
inventory, one short-lived container at a time and return to the original
stopped state. Require a reviewed, already cached Linux image pinned by
digest. If unavailable, stop and seek separate image approval. First confirm
Linux engine and cgroup limit support. Use pull=never, network none, a
non-root UID, read-only root, drop all capabilities, no new privileges, no
mounts, no Docker socket and no published ports. Use bounded stdin/stdout,
a 4 MiB tmpfs with noexec/nosuid/nodev, 64 MiB memory including tmpfs,
equal memory/swap limits, four CPU equivalents on the 16-logical-CPU host
and a 16-task PID cap. Check settings and guest CPU topology before launch.
Use the same inert Python math, positive and negative isolation controls,
normalized CPU and commit measurements, cancellation and slot-fencing tests.
Confirm the engine and guest afford no unintended host or network path.
Preserve separate broker and egress dispositions wherever the witnesses are
insufficient. Remove only the trial container and its disposable state.
This approval would exclude pulls, models, production changes and actual
LoRA. The two-step CPU FP32 trial still requires backend qualification,
roadmap clearance and separate execution approval.

## Review and cleanup

Functional 6→8 for matched diagnostics and rollback regressions. Security
5→6 for ledger-only protection and loader-stage attribution, with egress
open. Recovery 5→8 for real process exits and fail-closed split state, with
reconciliation and host reboot open. Testing 6→9 for signed rollback,
wrong-time, lost-handle and interrupted-publication cases with matched
controls. Architecture 7→8 for separate backend and admission experiments,
with a trusted witness required. Performance 5→8 for calibrated matched
CPU and memory sampling, with peak criterion failed. Compatibility 4→5 for
precise mapping differential and failed Python. Documentation 6→9 for the
frozen method, evidence paths and bounded fallback. Weighted 5.63→7.63/10
with all 80 applicable weight points assessed for this checkpoint. Science
and UX were inapplicable. This self-review does not confer qualification.

MSVC build, scoped Ruff and staged diff checks passed. 69 Python tests
passed, including 20 admission tests. Red regressions and full samples are
under .cache/native3. Recorded trial PIDs exited. Profile deletion succeeded.
Profile path, registry key, mapping, synthetic scratch and admission temp
directories were absent. Build outputs were removed. Frozen references
verified. Roll back the experimental changes with reviewed local reverts
of the diagnostics and admission commits. No migration, release or
production service changes.
