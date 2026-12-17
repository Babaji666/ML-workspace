# LPAC inert trial on Windows Home, 2026-12-17

Scope approved against 1766fe6. Harness 73daee3f5068993743566d27da1e58930e647769.
Build 26300 x64. Local evidence under .cache/lpac, one.log through seven.log
and cleanup.txt. Final executable SHA-256
95b8265308042369d6a47c42f16b08bf7b1489802413cb0cea3bc303f2b93e05.
No deployable worker. Exit zero means observation completed, never qualification.

Reproduce only under equivalent local approval from an x64 MSVC developer
PowerShell (14.51 toolset, Windows SDK 10.0.26100.0 installed here). Use a
trusted clean build directory, no competing launches. Run from stage-7.

~~~powershell
New-Item -ItemType Directory -Force .cache/lpac | Out-Null
cl /nologo /W4 /std:c++17 /MT /EHsc /Fe.cache\lpac\probe.exe /Fo.cache\lpac\probe.obj scripts\lpac\probe.cpp
if ($LASTEXITCODE) { throw "Build failed" }
$env:PYTHONPATH="$PWD/src"
../../.venv/Scripts/python scripts/lpac/run.py
~~~

The Python observer uses llm_windows.api. Native creation assigns the Job
atomically, before checking and resuming the suspended thread. This avoids
a separate assignment window. Only the anonymous pipe writer is inherited.
The helper and its text output are trusted synthetic fixtures. Never substitute
an untrusted executable. No production message parser or broker is provided.

## Disposition from seven.log

Three controls (idle, supervisor loss, timeout), seven LPAC launches
(three idle, two cancel, timeout, loss). Four full LPAC probes.

| Requirement | Result and boundary |
| --- | --- |
| Identity | PASS 7/7 LPAC. Image path, process ID, Job membership, AppContainer flag, exact SID, zero capability SIDs and WIN://NOALLAPPPKG unsigned value 1 verified before resume. Native token attribute layout is build-specific. |
| Runtime and staging | PASS static helper ran, input readable, write-open denied (5), pre/post hashes unchanged. No Python/DLL compatibility or concurrent source replacement proof. |
| Files and registry | PASS 4/4 denied private read/write and synthetic HKCU key access (5). Both full controls succeeded. No claim for arbitrary host paths, links or ambient grants. |
| Credential isolation | PASS synthetic secret file denied. INCONCLUSIVE for credential brokers. Require a disposable identity with a synthetic-only credential store. No vault interaction here. |
| Host launch | PASS private executable denied (5), controls launched it. INCONCLUSIVE for indirect brokers and system executables. Same-image spawn also denied. Test a scoped synthetic broker separately. |
| IPC | PASS inherited output under 4096 bytes with PID correlation and unrelated event denied (5). INCONCLUSIVE for production authorization, replay and malicious frames. Require authenticated scoped requests before broker integration. |
| Network controls | PASS both controls delivered exact synthetic DNS-format messages over IPv4 TCP, IPv4 UDP, IPv6 TCP, IPv6 UDP in that order to ephemeral loopback collectors. |
| Network denial | FAIL Winsock availability (WSAStartup 10107 on all four). INCONCLUSIVE separately for each transport and direct DNS. Values -1 mean skipped. No LPAC packets observed. No port 53 or external queries. Brokered DNS INCONCLUSIVE, deliberately unattempted. Require an isolated dual-stack sink, resolver attribution and positive controls with a functioning native stack, no blanket exemptions. |
| Descendants | PASS control child in Job and gone after timeout and last-handle loss. LPAC spawn denied (5), so inherited LPAC descendant restrictions INCONCLUSIVE. Keep single-process candidates, separately prove child policy or verify restricted child token before resume. |
| Resources | PASS 64 MiB Job/process configuration, 1 MiB allocation success, 128 MiB commit refused (1455), two-process limit read back and third control process refused (1816). CPU hard cap 25% configured and read back. Sustained throttling and aggregate pressure INCONCLUSIVE, require calibrated inert load. |
| Cancellation and recovery | PASS forced cancellation, 200 ms wait-timeout then termination, zero active after explicit stop, observed PIDs gone after supervisor exit 44. INCONCLUSIVE for durable lease recovery across host restart, graceful cancellation and interruption of the outer observer. |
| Cleanup | PASS all seven attempts returned profile deletion 0. Rechecked profile directories, mappings, HKCU canaries and temporary trees absent. No surviving observed Job PID. ACLs confined to deleted trees. Removed local build outputs. Keep only logs. |

## Measurements and corrections

First LPAC idle entry 7.671 ms, repeats 7.210 and 6.892 ms versus one
ordinary idle 6.229 ms (creation to worker entry including token checks).
First use of this profile, not cache-cold boot. Idle peak Job commit
757760–790528 bytes versus 774144 control. Full LPAC peak 2256896–2293760
bytes. Job CPU snapshots 0–15.625 ms are too coarse to infer incremental
CPU. No throughput, production latency or model budget claim.

Logs one–three retain token query error 87 and missing environment error
203. Used the underlying opt-out attribute and minimal Windows path variables.
Four failed at Winsock. Five recorded that failure separately. Six exposed
extra Job PIDs even on idle launch. Detached launches removed the extra
members in seven. Earlier active counts remain adverse evidence. Scoped Ruff
lint/format and staged whitespace checks passed after sorting imports and
wrapping the registry path.

Self-review, initial to final, 6.06 to 7.81/10 over 80/80 applicable weight.
Science and UI excluded. Scores concern the experiment only. Correctness
7→9 (separate startup failure from denied sockets), security 5→6 (verified
token and controls, missing egress proof), recovery 6→8 (live PID recheck,
no restart), tests 6→8 (matched controls, no broker), architecture 7→8
(atomic Job, native ABI dependency), performance 4→7 (idle comparison,
coarse counters), compatibility 6→7 (native executable only), documentation
6→9 (adverse runs and reproducible commands). No independent certification.

Hold runtime integration. Next approval can isolate a single-slot admission
trial across two disposable workspaces with inert processes, crash fencing
and zero stale publications. Resolve the independent isolation gaps above
before runtime qualification. Follow the [shared gates](shared-runtime-qualification.md)
including roadmap order or explicit narrow amendment before any CPU trial.
Rollback by reverting documentation then harness. No migration or service action.
