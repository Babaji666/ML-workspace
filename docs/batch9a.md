# Batch 9A · Disposable ownership and interruption recovery

Baseline 6eb2eee3b18ba51feef77e94c7e4e9e31b1ce032. Windows 11 build 26300,
CPython 3.12.10, SQLite 3.49.1, existing checkout environment. Scope is
a single disposable slot shared by cooperating controllers. No application
servers or actual profiling jobs were started. **Stop before 9B.** Atomic
admission and creation-time binding worked in the tested setup. The durable
ledger missed both latency screens and recovery after launch intent still
needs a design decision.

## Ownership tests

100 two-controller process races returned exactly one committed owner per
round (52 and 48 wins). The other controller got 99 busy refusals and one
unavailable refusal. A repeated active claim returned its original state,
a conflicting controller was refused, and replay of each retired claim
was rejected. A separate fence test rejected four old-generation transitions,
including the completion transition, and a wrong-epoch transition. The race
tests issue claims and do not spawn a worker. Controllers use synthetic
identities rather than independent server instances.

A separate observer opened a process handle while each child was alive and
checked its PID and creation time. The parent constructed an unnamed
non-inherited Job Object, set kill-on-close and one-process limits, and
supplied it in the creation attribute list for a suspended inert Python
child. Membership was verified with IsProcessInJob. No marker could appear
before the intended start. The observer retained a process handle, not a
job handle, which allowed last-job-handle closure to terminate a child
when the controller exited. There was no unbound launch fallback.

| Controller exit point | Cases | Result |
| --- | ---: | --- |
| Reserved without launch intent | 10 | Recovery verified controller exit through the original process handle, then reclaimed the slot. Negative evidence was rejected. |
| Intent committed, before process call | 10 | Quarantined. The protocol cannot prove whether launch happened from this durable state alone. |
| Created suspended, before persisted worker binding | 10 | Exact child exit observed. The ledger retained capacity. |
| Bound, before useful work | 10 | Exact child exit observed. The ledger retained capacity without recovery-visible exit evidence. |
| After worker started | 10 | Exact child exit observed. The ledger retained capacity without recovery-visible exit evidence. |

Separate controls verified orderly finish, cancellation before intent and
cancellation of a running worker. An invalid job-list control returned
Windows error 6 and left the launch intent quarantined. No launch marker
was produced. There were 30 observed child exits in the 50 interruption
cases. Observer evidence was deliberately withheld from automatic post-intent
recovery. This design currently makes no automatic reclamation promise
after intent, including bound work. No reboot or parent-job compatibility
matrix was exercised. The ordinary desktop process layout alone was tested.

## Durable ledger behavior and timings

A transaction uses BEGIN IMMEDIATE and FULL synchronous, validates the
state digest against a separate witness, and writes the flushed replacement
witness before committing SQLite. Crash injection before the witness
write recovered the original committed state in 10/10 trials. An exit
after witness replacement but before commit blocked admission in 10/10.
Ledger-only historical rollback, damage and a missing ledger were refused.
Absence never initialized a replacement. Co-rollback of all evidence and
power-loss durability are unqualified. This digest witness and cooperative
harness provide no same-user tamper resistance. Retired operation history
is bounded at 512 in the trial. Production retention and compaction are open.

| Measurement | n | p50 ms | p95 ms | Max ms | Gate |
| --- | ---: | ---: | ---: | ---: | --- |
| Warm uncontended claim or release | 200 | 15.766 | 19.059 | 53.211 | Failed 5 ms |
| Refusal with writer held | 20 | 76.698 | 86.263 | 86.515 | Failed 50 ms |
| Race winners | 100 | 7.245 | 9.441 | 112.073 | Diagnostic |
| Race busy refusals | 99 | 26.159 | 34.743 | 48.958 | Diagnostic |
| Race unavailable refusal | 1 | 104.911 | 104.911 | 104.911 | Diagnostic |

The configured SQLite busy timeout was 20 ms. It did not bound the
complete request. A subsequent 80-transition diagnostic measured a
15.720 ms total median and 2.416 ms median inside witness writing. Its
13.138 ms median remainder is computed per request. It includes the
database and other work, without detailed attribution inside SQLite.
Do not infer that removing the witness would satisfy the screen. The
race split establishes progress by both synthetic contenders in this
trial, without a starvation bound or end-to-end latency qualification.

## Review and next decision

The first smoke run exposed an isolated interpreter import path issue and
a SQLite connection left open by the initializer. The harness now passes
explicit source and dependency paths and closes the initializer connection.
The full trial and negative controls passed their safety assertions.
The original smoke logs and adverse latency measurements are preserved.
Trial roots and observed child handles were cleaned. No production files,
schemas, APIs, runtime activation or profiling thresholds changed.

Do not approve 9B yet. Retain creation-time Job Object assignment as
a candidate. A separately reviewed design should first establish who
retains trustworthy exit evidence after controller loss and consider a
bounded persistence path that can meet the latency thresholds with its
freshness controls intact. A short-lived handle guardian is an option.
Its own crash and availability must be analyzed. Avoid general-purpose
scheduling and retain manual reconciliation for ambiguous ownership.
Profiling throughput, aggregate accounting, full retention and advanced
runtime qualification remain outstanding.

Initial and revised scoped self-review 6.31 to 7.63/10 over 80/80 applicable
rubric weight. Functional 6 to 8 (100 races, one slot only), security 7 to 8
(actual job membership and stale rejection, trusted same-user assumption),
recovery 5 to 7 (real interruption and commit tests, post-intent capacity
still quarantined), testing 6 to 9 (repeated faults and negative controls,
one host), architecture 8 to 7 (durable two-write protocol and availability
cost), performance 5 to 4 (measured screen failure), compatibility 7 to 7
(existing Windows environment only), documentation 6 to 9 (raw adverse
evidence and explicit scope). Scientific and UX dimensions are inapplicable.
This is self-review and provides no independent qualification.

Evidence is in .cache/stab-batch9a including plan.txt, proof9.py, native9.py,
ledger9.py, full.jsonl, negative.jsonl, timing.jsonl, summary.txt and smoke logs.
Rollback of tracked work is a reviewed revert of this documentation checkpoint.
