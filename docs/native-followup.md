# Native follow-up, Windows Home 26300, 2026-12-17

The owner accepted the [first inert trial](lpac-inert-trial.md) in its scope.
[Protocol](../scripts/lpac/protocol.md) 7d863fc preceded runs. Admission
97d010a and 8eae8e9, native 71e2d0f. No production changes. Decision **hold**.

Reproduction under the same approval uses the prior MSVC build instructions
with the parent Python 3.12 environment and PYTHONPATH pointing to src.
Run scripts/lpac/follow.py instead of run.py, then python -m pytest -q -s
scripts/lpac/test_admission.py tests/finetune. Remove generated probe.exe
and probe.obj from .cache/lpac. Keep logs outside Git. Use a trusted build
directory. The CPU calculation requires this 16-logical-processor host.
Only reviewed synthetic workers are permitted. No general executable input.

## Evidence and dispositions

Ignored .cache/native2/final.log includes hashes and 39 samples. Exit 1,
21 trials flagged, including overlapping failures. stats.txt summarizes
all rows (True means ordinary control, empty means unavailable).
No previous thresholds or adverse results superseded.

* R1 **Pass** for observed LPAC SID, opt-out, no capabilities, owned suspended
  startup, private file, synthetic secret, HKCU key, named event and private
  executable denials. Retain prior two-process positive launch control.
  Single-process control now rejects other executables too. **Inconclusive**
  for other ambient grants, indirect execution and credential brokers.
  No credential store interaction. Require separate disposable identity
  approval and isolated synthetic broker witnesses.
* Winsock **failed** 6/6 LPAC probes (10107). KEY_READ and KEY_QUERY_VALUE
  opens on WinSock2 Parameters and Protocol_Catalog9 gave error 5 exclusively
  in LPAC. No values read. Catalog access is a lead, not a proven cause.
  Ordinary controls delivered all 24 loopback messages. **Inconclusive**
  IPv4 TCP, IPv4 UDP, IPv6 TCP, IPv6 UDP, direct DNS and brokered DNS.
  No LPAC sends attempted after startup failed. Obtain narrow OS failure
  attribution before any policy decision. Require a functioning native
  stack and isolated dual-stack resolver witnesses for egress claims.
* R2 **Pass** in the cooperating controller experiment. A private temporary
  SQLite ledger per trial, one signed state record under BEGIN IMMEDIATE,
  synchronous FULL, channel-scoped operation, plan and generation. Three
  two-process races, one new claim per race, zero observed double owners,
  premature releases or stale publications. Positive publication once.
  Retried identical claims returned existing state. Changed plans, wrong
  channels, invalid signatures, malformed fields, oversized frames, stale
  generations and repeated publication rejected. Bounded pipe receive
  precedes admission. Missing, damaged and exclusively locked ledgers fail
  closed. Bind a live process by PID and creation time. Require matching
  signalled handle and successful exit for publication. Killed worker,
  supervisor loss after binding, transaction interruption and lost commit
  acknowledgement tested. A surviving trusted controller holds the key
  and worker handle. A pre-bind orphan reservation stays blocked.
  **Inconclusive** autonomous recovery without that controller, rollback of
  a valid old ledger, host reboot and adversarial same-user isolation.
  No machine-wide exclusivity, production publication or integrated launcher.
* R3 **Pass** ordinary staged CPython 3.12.10 startup, threading, math,
  zlib round trip, immutable input and exact scratch result. **Fail** LPAC
  interpreter startup 6/6 (0xC0000022). Read/execute open of staged
  python312.dll succeeded, loader returned 5. Version, bcrypt and VC runtime
  loads succeeded. Dependency chain cause unresolved. LPAC Python imports,
  calculations and scratch **inconclusive**. No third-party runtime tested.
  **Pass** native single-process Job with eight threads, active limit one,
  both child attempts denied (1816) per diagnostic, no second live PID.
  Descendant inheritance remains unqualified.
* R4 **Pass** per-process 64 MiB test, 1 MiB commit succeeded and 128 MiB
  commit failed. **Fail** aggregate-only peak criterion across six samples.
  Allocation returned 1455 but reported peak was 135299072–135720960 bytes
  across diagnostic runs (final 135372800–135704576). Actual resident
  allocation cannot be inferred. Correlate current and peak commit during
  rejection. **Fail** CPU observation. Eight threads, two seconds, CPU ms
  divided by 320 for percent. Ordinary demand 49.85–49.90%, capped ordinary
  28.76–30.47%, LPAC 28.76–28.91% against 27% maximum. Using full elapsed
  time also exceeds 27%. No scheduler cause established.
* **Pass** observed output under 4096 bytes, native 32-byte scratch writes,
  unchanged staged digests, cancellation through zero active in at most
  33.071 ms for ready workers. Hard disk quota **inconclusive**. Prior
  timeout and Job last-handle loss evidence stands for the original profile.
  No reboot. **Pass** cleanup checks in cleanup.txt for four runs, all
  recorded final PIDs gone. Removed build outputs and trial databases.
  The intermediate timeout lacked per-PID confirmation.

Creation to ready, ms in trial order, and peak Job commit, bytes:

| Mode | Ordinary | LPAC |
| --- | --- | --- |
| Native | 9.197 / 7.231 / 6.320, 765952 | 7.111 / 7.732 / 7.447, 757760 |
| Python | 52.910 / 22.715 / 21.052, 6991872 | unavailable |
| Python plus imports, calculation and write | 69.490 / 68.187 / 70.465, 11329536 | unavailable |

Native idle CPU below counter resolution. Ordinary Python CPU 0–15.625 ms,
combined 46.875–62.5 ms. No cache-cold or isolated import-cost claim.

## Review

a.log first peak failure, b.log escaped newline timeout, c.log corrected
load frame and separated DLL diagnostics. Retained the original failed
checks while collecting independent rows. slot1.log, red.log (missing scope
argument), slot2.log and boundary.log record channel review and regressions.
62 passed (13 admission, 49 fixtures), scoped Ruff passed. Self-review
5.75→7.50/10 over 80/80 applicable weight. Functional 6→8 (independent
failure reporting), security 5→6 (channel binding, egress unresolved),
recovery 6→8 (lost reply and lock, no reboot), tests 6→9 (real contention
and negative control matrix), architecture 7→8 (shared ledger, controller
dependency), performance 5→6 (elapsed cross-check, failed ceilings),
compatibility 4→5 (loader differential, Python blocked), documentation
6→9 (frozen protocol and retained failures). Science and UI excluded.

First isolate the denied loader and Winsock operations using approved
process-scoped diagnostics. No blanket grants. Resolve CPU and aggregate
accounting, broker and admission gaps, then repeat failed gates. Only after
[roadmap clearance](shared-runtime-qualification.md) and separate approval
may a pinned disposable two-step CPU FP32 trial proceed. Revert these
experimental commits in reverse order to remove the harness additions.
