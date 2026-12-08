# Stage 7.4e R2.5b.0 operating-envelope and production review

The existing process prototype is a disposable measurement instrument. The scheduling API, parent workspace ownership and production worker implementation remain untouched. R2.5b is subject to separate approval.

## Proposed production operating policy

| Decision | Proposed policy and verification |
| --- | --- |
| Scope | Use the existing synchronous profile GET and profile result schema. Leave imports, inference, training and other workloads on their separate existing paths. Select only a trusted shipped worker entry point. |
| Capacity | Pilot a maximum of two active Windows spawn workers per local workspace server with no waiting requests. Measure total memory and fairness before fixing a deployment budget. An overloaded request gets HTTP 503 with a proposed Retry-After of 1 second. This is a retry hint, never a queue position or completion estimate. Record all refused and completed jobs. |
| Parent and request safety | Keep loopback origin/policy checks, lock ownership, database access and publication in the parent. Resolve a version through SQLite to a validated lowercase digest inside the workspace. Bind every job and result to request ID, dataset version, digest and a parser revision. Children receive read-only scoped inputs and never execute uploaded code. |
| Startup and readiness | Warm or lazily spawn only a bounded worker count, with an explicit starting state and a bounded readiness deadline. Startup failures return a retryable storage/service failure, and no capacity is exposed until a worker is ready. Verify Windows standalone and installed base/ML entry points without relying on the repository benchmark script. |
| Disconnect and deadlines | A dropped caller ends its HTTP wait. An active job stays charged until actual exit or verified completion. Derive hard job and startup deadlines from agreed near-limit cases on both power modes. ProcessPoolExecutor in Python 3.12 cannot target a timed-out running future for termination. For actual hard deadlines, prefer parent-owned, individually supervised worker handles. Require terminate-and-join and discard late or duplicate results before replacement. |
| Communication | Prefer bounded typed messages over a private authenticated-by-ownership process channel. Validate identity and the length before allocation. Use bounded chunks and verified aggregate length. Oversized exact results require a separately approved compatible stream or disposable spill strategy. Never convert a transport ceiling into a silent input or output truncation. The prototype's 1 MiB result cap is not a production budget. |
| Worker failure and replacement | Keep explicit dispatch, admitted, started, finished, draining and exited states. Separate invalid dataset evidence from worker infrastructure failure. Replacement may occur only after actual exit, with capped retry/backoff and startup checks. A failure response and a subsequent successful caller are independent. Fault-inject exit, truncation, wrong identities, hung and late replies. |
| Shutdown and rollback | Stop admission on shutdown, drain in-flight work within an agreed bound, then terminate and join only owned workers. Remove transient I/O and leave the original workspace intact. Define runtime rollback to the accepted in-process endpoint after the pool fully drains and the workspace lock remains or is safely reacquired. |
| UI | Continue to show waiting for the dataset profile, retry after known service overload and standard verified result/error states. Keep dataset and run navigation independently available. Cancellation/progress UI requires a backend signal with those semantics. |

## Production implementation sequence for review

1. Agree on limits using real installed-wheel tests, including memory across both child processes, the parent, worst supported dimensions and oversized exact output. Set a hard per-job admission and resource policy only after validating the envelope. Choose a bounded private spill or streaming transport if exact outputs cannot fit the agreed in-memory budget. Keep full verification and exact CSV arithmetic.
2. Write red tests for admission, rejection, startup failure, verified input identity, late worker results, crash, timeout, cancellation and shutdown. Implement the worker boundary behind the existing route. Keep storage writes, authorization and discovery in the parent and maintain compatibility with schema 5 and historical evidence.
3. Integrate only user-visible statuses backed by approved backend outcomes. Verify dark/light desktop/mobile, keyboard, actual zoom and recovery. Repeat detached-work and owner stop tests on disposable workspaces.
4. Run fresh Python and Playwright suites, security and scientific regressions, integrity and version checks, packaged base/ML and independent installation, controlled AC and battery repeats and a sustained resource soak. Require mixed p95 ≤100 ms with two admitted profiles, tall median <11 seconds, idle within a matched accepted band, and stable admitted-work recovery. Preserve the 200-run midpoint overhead and single-large-experiment SQL caveats. If parser time remains too high, separately measure per-cell observation, conversion failures, quoting and digest I/O. Consider an exact fast path for common numeric tokens only after differential signed-zero/non-finite/histogram testing. Keep that correction outside worker architecture approval.

Keep credible memory budgets as a measured envelope with headroom. A per-process peak sum is conservative for simultaneous RSS but misses unmeasured workspace sizes. Establish memory under the two admitted widest profiles and while an import runs. Refuse additional admission explicitly before saturation. A kill or shutdown is verified using the child process identity and actual join, never by assuming that removal of the future released the process.

## Measured operating envelope

The current and process wide blocks both started at ACPI status 2 and 41.05°C on the Windows thermal zone. Boundary CPU load samples differed. Keep battery-mode qualification open. Earlier battery measurements cover a current-scheduler control from R2.5a, without an equivalent process run in that period.

| Probe | Current | Windows spawn prototype |
| --- | ---: | ---: |
| Near-cap wide input | 104,857,371 bytes | Same SHA-256 |
| Wide verified output | 30,941 bytes | Byte-identical |
| First wide profile | 5.375 s | 5.836 s |
| Next wide profile | 5.541 s | 5.266 s |
| Explorer p95 with two admitted wide profiles | 39.83 ms | 4.33 ms |
| Two-wide-profile makespan | 11.30 s | 7.80 s |
| Explorer p95 with a tall profile and distinct near-cap wide import | 32.68 ms | 5.16 ms |
| Tall-profile plus import makespan | 11.63 s | 9.89 s |
| Valid 16,000-column input, 320,002 bytes | HTTP 200 and 2,096,186 bytes | HTTP 500 from the 1 MiB prototype cap |

All jobs in both mixed workload cells completed with 200. The import-overlap fixture changed one header character in a legal wide CSV, so it exercised full validation and new blob publication. The original near-cap wide results matched by SHA-256. The artificially wide header is legal under today's upload checks. It is a compatibility counterexample, not the maximum output possible under the 100 MiB upload cap. Do not qualify production until framing/spill and its resource budget cover the supported output envelope. There is no approved lower column limit.

In the two-wide cell the process parent peak RSS was 61,751,296 bytes. Individual child peaks were 52,645,888 and 52,408,320 bytes. Their sum is 166,805,504 bytes (159.1 MiB), an upper estimate formed by adding per-process peaks. The current parent peak was 61,833,216 bytes. The profile-plus-import process parent reached 64,327,680 bytes. Use provisional investigation thresholds of 96 MiB for the parent, 80 MiB per child and 256 MiB aggregate for these specific common-shape trials. These thresholds are not production budgets for arbitrary accepted headers or a large future workload. Re-measure the binding case with the real production IPC and full supported shapes before setting limits.

The Windows standalone spawn identity probe took **589 ms** for the first result and **0.48 ms** for a subsequent identity round-trip. A controlled abnormal exit raised BrokenProcessPool, a fresh pool restored the same interpreter/module identity, and a separate owned worker was forcibly terminated and joined. No live children remained after those direct probes. The loopback comparison still needs production crash/error mapping and worker replacement tests, since the production endpoint continues to use the existing scheduler. A 10-second startup timeout, 120-second active deadline and 15-second drain window are proposed validation candidates. They need confirmation under both power modes before acceptance.

The prior external-power tall-process median was 13.079 seconds. The two-worker isolation result improves overlap, while CSV parsing still spends a large portion of one core per admitted profile. R1 and R2 attribution identify per-cell observation/float conversion as major costs even with warm file bytes. Run a separate parser differential first. Compare parse-only, digest-only and total times on equal tall mixed and numeric fixtures, then test a strict common-token fast path with exact fallback. Avoid short-circuiting mixed-column non-finite counts or publishing before digest verification. Signed zeros, Unicode whitespace, non-finite values, numeric rounding, histogram edges and late-invalid records remain explicit invariants.

## Retention, limitations and evidence

The focused process retention run completed **23 profiles over 180 seconds**. At every sampled end, active and admitted work and staged uploads were zero. Parent RSS was 60.22–60.95 MB and private bytes were 47.05–47.71 MB. The child servicing the repeat had 52.57–54.90 MB RSS and 40.46–43.08 MB private bytes. Parent handles ranged 226–231 and the sampled child held 181. The installed Windows process prototype drained and joined both children, leaving an empty child list. These samples cover repeated small profiles after near-cap work. Sustained near-cap and mixed retention beyond this short run, a battery-mode process block, a complete output envelope, and production crash/timeout behavior still require qualification.

Reproduce with the accepted installed wheel and [measure_worker_envelope.py](../../scripts/measure_worker_envelope.py), passing the frozen benchmark workspace and an ignored private log directory. It copies every workspace before publishing, corrupting, or profiling data. [Ordered envelope samples](stage-74e-r25b0/envelope.jsonl) · [Cooperative shutdown](stage-74e-r25b0/shutdown.jsonl)
