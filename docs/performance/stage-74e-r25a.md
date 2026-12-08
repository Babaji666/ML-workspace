# Stage 7.4e R2.5a scheduling comparison

The accepted discovery and exact CSV code is checkpoint 8717dd2. This work compares policies in a local, disposable benchmark process using the accepted installed base wheel. Production API, admission, dependency and workspace ownership code are frozen.

## What was compared

| Mode | Experiment policy |
| --- | --- |
| Current | The actual profile endpoint and existing AnyIO worker path. Common instrumentation records admission, worker lifetime and completion |
| Bounded admission | At most one active subject profile and one waiting profile. The two-profile benchmark admits both |
| Dedicated threads | At most two active subject profiles on an explicit separate thread pool |
| Windows process isolation | At most two active subject profiles on a Windows spawn pool. The server resolves version → trusted digest, owns the workspace and performs API writes. Worker receives a fixed disposable root and parent-selected digest, verifies existing bytes and uses the same installed exact parser |

All alternatives cap accepted plus pending profiles at two. Extra requests in the separate saturation test receive an experimental 503 and are counted; the main two-profile cell requires two successful results. The variant-controlled request path concerns profiling. CSV import remains the installed application path. None of these fixture-only policies alters the supported API. The process pair uses the private Python executor channel with trusted code on both sides. It transfers identifiers plus bounded result bytes, and cross-checks job, version and digest before presenting output. This prototype transports errors privately; a production boundary should use typed finite envelopes and transport-level bounds.

Use identical fixture digests, real loopback requests and new workspace copies. The instrumented loop produces ordered Explorer samples, job outcomes, queue and worker timestamps, event-loop delay and instantaneous worker/parent resource evidence. The three separately timed tall requests are warm after the workload cells. The two-profile result is successful only when both admitted requests complete. The corruption case changes only a copied blob, expects the verified profile read to reject it, and does not touch registered archived evidence. Disconnect sends a GET over a real socket and closes after the server observes admission. A running worker retains its capacity and finishes, then the harness measures recovery. The probe samples event-loop delay every 25 ms. Boundary power and background observations are emitted with each block. Any absent host telemetry is marked as a limit on comparability.

Reproduce the primary experiment with the installed base-wheel Python and **scripts/measure_scheduling.py** on the existing frozen input workspace. The script always copies the input and changes only that temporary copy. Keep the client and server in separate interpreters. Record actual Python executable, version, installed source path, worker and wheel hashes. Run UI inspection and other benchmark tools outside timed scheduling blocks.

## Production decision gates

A 100 ms mixed Explorer p95, a sub-11-second 100 MiB tall median, idle in the approved matched band and completed admitted work are distinct requirements. Queueing trades Explorer latency for completion time. Evaluate throughput and the second caller's wait before approving any policy. Dedicated threads remove worker-lane contention but still share Python execution. Process isolation can separate interpreter CPU pressure, while import still competes in the server process. Separate aggregate RSS and private-memory accounting, including children. Treat sampling as a lower bound for transient peaks.

If a process design merits production work, require an owner-approved R2.5b plan and frozen acceptance bands under comparable power and temperature. Keep API middleware, workspace lock and SQLite writes in the parent. Allowlist executable identity at install time, start with Windows spawn behind the normal CLI entry point, send bounded typed messages through a private channel and retain checked run-independent dataset-version/job/digest identity. Pass handles or tightly scoped validated identities, retain complete digest and parse integrity, and reject oversized or malformed replies before unbounded allocation. Use a bounded pool with visible overload semantics chosen by the owner. Preserve state-machine ordering from admission through actual worker exit; queued cancellations can remove work and running cancellation needs a measured cooperative or terminating contract. Design for process startup failure, crash, disconnect, late replies, draining and shutdown. Deliberately distinguish ending the browser wait from stopping work. Never execute uploaded code or deserialize model pickle artifacts.

Before implementing any production change, write failing tests for all admitted/queued/overload transitions, independent reads, exact result parity and input binding, malformed/oversize replies, worker crash/termination, importer integrity and resource recovery. Measure boot time, process/private peak memory including workers, idle, two admitted profiles, import mix, cancellation and retained-memory soak. Then verify all Python/browser, scientific and security contracts, historical archives, schema 5, Explorer four-query budget, asset/build/dependency checks, and installed base and ML wheels. Desktop/mobile workload presentation and state semantics follow the reviewed interface proposal. A missed gate remains open and is recorded against the user-approved threshold.

## Exploratory pass and rerun rationale

The first startup attempt hit a benchmark-only FastAPI dispatch binding error. The installed wrapper exposes endpoint arguments as arguments, and the probe incorrectly expected values. The failed block produced no performance rows. Corrected the instrumentation and reran. Ruff formatting corrected the initial long lines and import ordering. The corrected pass completed six cells per mode with successful verification and cleanup.

ACPI status was 1 for the current block. It changed from 1 to 2 during bounded admission. The dedicated-thread and process blocks both reported 2. Compare these exploratory numbers only within that limitation. The ACPI sensor queried by the first harness exposed no temperature. A Windows performance-counter thermal zone was available for the controlled rerun.

| Mode | Idle p95 | One profile p95 | Two profiles p95 | Profile + import p95 | Failed profile p95 | Disconnect p95 | Tall median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Current | 6.02 ms | 95.80 ms | 184.41 ms | 153.01 ms | 7.81 ms | 67.45 ms | 20.301 s |
| Bounded admission | 4.20 ms | 95.84 ms | 111.18 ms | 52.29 ms | 2.43 ms | 33.39 ms | 8.799 s |
| Dedicated threads | 2.04 ms | 27.43 ms | 171.34 ms | 45.37 ms | 2.05 ms | 32.48 ms | 8.772 s |
| Spawn process | 2.33 ms | 2.19 ms | 2.09 ms | 3.81 ms | 2.26 ms | 1.98 ms | 8.609 s |

The exploratory process block finished both admitted profiles in 8.69 and 9.35 seconds. Worker CPU was 8.69 and 8.77 seconds. The extra process started about 548 ms after admission, including spawn/dispatch. The app's sampled peak RSS was 61.26 MB, and the isolated workers reported individual peaks of 52.31 and 52.11 MB. Summing per-process peaks gives a conservative footprint indicator and does not establish a simultaneous working set. The process launched from the existing installed base wheel and returned the same exact CSV response bytes as the thread and current paths. This qualifies the experiment's installed import and Windows spawn path only. A future production wheel must package its worker independently of this benchmark script.

In a separate real-loopback capacity probe, the first request disconnected while two requests were admitted. Current scheduling accepted the third request, and the three bounded alternatives returned the prototype 503. The second connected request and a later recovery request returned the verified exact result on all four modes. This check demonstrates admission lifetime through worker completion. It does not demonstrate forcible in-flight cancellation. Every pool emptied on cooperative server shutdown. The process prototype joined its children and recorded an empty live-child list.

## Middle-offset discovery

A separate disposable real-loopback check uses the R1 many-experiment seed and 100 ordered measurements after warm-up per sort direction. The accepted R1 and R2 installed wheels produced byte-identical responses at all six middle offsets, including exact totals and order. Both blocks sampled ACPI 2. Background CPU snapshots differed, so these measurements supplement the accepted deep-page scope.

| Seeded runs | Offset | Newest p95, R1 → R2 | Oldest p95, R1 → R2 |
| --- | ---: | ---: | ---: |
| 200 | 100 | 5.20 → 5.98 ms | 4.28 → 4.94 ms |
| 1,000 | 500 | 6.86 → 5.54 ms | 5.71 → 5.49 ms |
| 10,000 | 5,000 | 58.13 → 15.28 ms | 36.95 → 30.54 ms |

Keep the 200-run overhead and single-large-experiment SQL work caveats in final discovery qualification. The deep-page gate was defined for the original deep fixture, so these midpoint data do not redefine it.

## Proposed R2.5b sequence for owner review

1. **Establish the operating envelope.** Repeat the matched matrix on AC and battery with baseline brackets. Pin fixture, CPU/power, thermal start, installed identities and system-load bands. Publish idle and mixed samples, per-job p95, completed throughput, queue residence, time to spawn, parent/child private bytes, handle counts and sustained recovery. Include profile + import, near-limit wide and late-invalid CSV. Confirm no queueing candidate meets latency by rejecting one of the two required jobs. Select the memory budget only after the sustained and cold-start repeat. Keep non-passing resource conditions visible.
2. **Implement only a profile worker boundary if approved.** Keep the supported synchronous GET contract, parent ownership, schema and validated snapshot identities. Prototype bounds were two subprocess slots with no unbounded pending queue and a 1 MiB serialized profile result cap; qualify limits against supported wide input and agree on overload status/retry in review. Start with a static private worker entry point shipped in the wheel. Bind result to request ID, dataset version, exact digest and parser revision. Strictly validate bounded replies. Gracefully keep caller-independent work charged after a disconnect until it finishes. On proposed server drain, stop admission, bound drain, and verify any required terminate-and-join before freeing capacity. Crash, timeout and integrity errors must never look like completed profiles.
3. **Wire context and errors to the existing UI.** Extend Dataset profile cards only when the approved API provides a real overload state. Retry uses the current dataset identity and preserves navigation. No queue position, percent, or promise of stopped work. Use a fault-injection fixture for unsupported cancellation, late results and storage corruption. Keep production rollback straightforward by preserving the existing profile function and keeping the scheduler behind one scoped boundary.
4. **Qualify the production wheel and close only verified scopes.** Record red tests first, then full suites with archived fixtures, proof of process startup and cleanup in the installed base and ML wheels, exact analysis outputs, parent-owned writes, no-held-out exposure, four-query regression, complete UI/accessibility grid, packaging and dependency checks. Repeat the frozen gates and sustained soak. User review is required for overload semantics and any deadline, process budget and final disposition. Estimated 3–5 engineering days plus power-mode and sustained qualification.

## External-power rerun

The order was current A1, process P, dedicated thread T, admission B and current A2. A2 repeated the central idle, two-profile and solo cells. All five blocks sampled the Balanced scheme and ACPI status 2 at both ends. The first block's thermal reference was 45.05°C. The process and admission blocks started 4°C and 6°C cooler, respectively, after the cooldown/check window. This exceeded the predeclared 2.5°C start band, so treat the complete matrix as power-matched with residual thermal variation. The Windows temperature is an ACPI zone proxy. Boundary CPU samples cannot prove identical load throughout a block.

| Mode | Idle p95 | One-profile p95 | Two-profile p95 | Profile + import p95 | Corrupt-profile p95 | Disconnect p95 | Tall median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| current A1 | 3.25 ms | 56.50 ms | 189.92 ms | 77.62 ms | 3.00 ms | 32.41 ms | 12.706 s |
| process P | 3.20 ms | 3.97 ms | 4.18 ms | 5.92 ms | 3.74 ms | 3.39 ms | 13.079 s |
| thread T | 4.23 ms | 44.11 ms | 144.29 ms | 67.21 ms | 3.10 ms | 45.19 ms | 13.994 s |
| admission B | 3.27 ms | 31.53 ms | 36.28 ms | 91.73 ms | 3.11 ms | 34.00 ms | 13.060 s |
| current A2 | 3.04 ms | — | 162.32 ms | — | — | — | 15.940 s |

| Two-profile cell | Slower job | Jobs/s | Peak loop delay | Server CPU | Profile worker CPU | Parent peak RSS | Child peak RSS | Longest dispatch wait |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| current A1 | 27.13 s | 0.074 | 54.25 ms | 27.39 s | 12.91, 13.78 s | 61.01 MB | — | 0.67 ms |
| process P | 16.89 s | 0.118 | 7.43 ms | 0.50 s | 16.86, 15.67 s | 61.27 MB | 52.29, 52.10 MB | 565.43 ms |
| thread T | 26.78 s | 0.075 | 52.08 ms | 27.11 s | 13.58, 12.84 s | 62.00 MB | — | 0.40 ms |
| admission B | 26.37 s | 0.076 | 72.48 ms | 26.39 s | 12.84, 12.98 s | 60.49 MB | — | 13160.33 ms |
| current A2 | 27.20 s | 0.073 | 109.94 ms | 27.56 s | 12.97, 14.05 s | 61.42 MB | — | 0.54 ms |

For threads, parent CPU includes the profile workers. For process mode, add the child CPU separately. Each RSS peak is process-local, and their sum is a ceiling estimate for this run. The workload overlap check initiates an exact tall re-import during an admitted profile; the snapshot contents deduplicate, while CSV validation and metadata publication still run. New-blob and late-invalid import combinations remain in the production qualification plan.

## Native control and regression verification

A separate uninstrumented real-loopback invocation of the installed scheduler measured 2.57 ms idle, 92.76 ms with one profile, and 387.09 ms with two profiles. ACPI sampled external power and 42.05°C at both boundaries. This control bypasses the scheduling comparison wrapper and its shielded coroutine. The observed wall-time effect varies, but the production scheduler clearly still exceeds 100 ms in this run. Do not use these results to replace the frozen R1 idle band.

The focused discovery and run-identity suites were executed after timing and passed **18 tests in 10.61 seconds** with one existing TestClient deprecation warning. These cover exact order, count/page snapshot and constant Explorer query budget. The live dashboard inspection used the accepted installed wheel and confirmed the existing two surfaces at 1366 and 360 px. Production code and assets did not change. Full Python/Playwright, independent accessibility, live advisories and release wheel requalification remain gates for a separately approved production change. The earlier R2 suite record remains applicable evidence for that unchanged build, separate from these executed checks.

The accepted wheel file SHA-256 is 57b08be74073d8a2027aec6284b6f7a722ef5d032384aecb3cd53777c053a95e. CPython 3.12.10 imported profiling and rerun-worker code from its installed site-packages, with the distribution still displaying 0.2.0rc6. The [R2 build record](stage-74e-r2/build-identities.txt) binds that physical build to the accepted source and wheel. Developer distribution naming remains tracked in S7-010.

## Matched-temperature process confirmation

The final adjacent two-mode block had matching **41.05°C** starting readings and ACPI status 2. Current sampled 6% → 0% background CPU and 41.05°C → 41.05°C. Process sampled 3% → 7% and 41.05°C → 42.05°C. Background applications were not deliberately loaded, and the benchmark work was serial. These conditions confirm the effect for this workload on this host, within the limits of sampled platform telemetry.

| Metric | Current A3 | Spawn process P2 |
| --- | ---: | ---: |
| Explorer p95 with two 100 MiB profiles | 285.01 ms | 4.19 ms |
| Idle Explorer p95 | 3.36 ms | 3.80 ms |
| Admitted profiles completed | 2/2 | 2/2 |
| Slower profile | 30.31 s | 18.14 s |
| Completed profiles per second | 0.066 | 0.110 |

The two active calls returned the same exact profile body as the earlier builds and modes. The final capacity command was repeated using the checked-in reproduction helper. The disconnected call kept its capacity, excess got 503, and the remaining admitted and later recovery profiles returned 200. No active profile, staged upload or live pool child remained after cleanup. The temporary counterpart files are removed by the harness. These short tests leave sustained memory, independent installation and production shutdown-on-crash qualification open.

## Recommendation and acceptance

Recommend process isolation as the leading **R2.5b candidate for review**. It reduced mixed p95 consistently without refusing either measured profile. Dedicated threads missed both passes (171.34 and 144.29 ms) and still shared interpreter CPU. Bounded admission passed in one run and missed in another (36.28 and 111.18 ms). The second profile waited 13.16 seconds in the external-power run. It remains a lower-memory alternative with a materially different queue experience. The isolated parser's CPU did not consistently decrease. The benefit was faster independent requests and shorter overlapped job completion.

| Existing gate | Disposition |
| --- | --- |
| Explorer mixed p95 ≤100 ms | Process passed the measured cells at 2.09, 4.18 and 4.19 ms, with both admitted loads completed each time. Current and dedicated threads missed. Admission was inconsistent |
| 100 MiB tall median <11 s | Open. The external-power controlled run measured 13.079 s for process, 13.994 s for thread, 13.060 s for admission, and 12.706/15.940 s for current. The lower exploratory medians came in a different period |
| Idle within comparable baseline | Open. The main process idle was 3.20 ms inside the current 3.04–3.25 ms brackets. In the matched-temperature confirmation it was 3.80 ms versus 3.36 ms. Earlier R1 bands remain separate |
| Admitted work and recovery | Passed in the measured cells. Separate overload checks record true 503 responses and are excluded from the p95 comparison. Sustained resource and failure qualification still required |
| Experimental production boundaries | Passed. Source, dependencies, wheel assets, workspace fixture and frozen release refs remain at the accepted scope |

Keep the R2.1 optimization and existing scheduler in the accepted application. Scheduling alone does not close the CSV or idle targets. R2.3 and R2.4 remain designs, and owner approval is required for R2.5b. The complete [19-issue register](../ISSUES.md) retains all unresolved dispositions.

## Evidence and reproduction

- [Exploratory ordered samples](stage-74e-r25a/exploratory.jsonl), [external-power matrix](stage-74e-r25a/controlled.jsonl), [matched confirmation](stage-74e-r25a/temperature-matched.jsonl), [native control](stage-74e-r25a/native-current.jsonl) and [native conditions](stage-74e-r25a/native-environment.jsonl).
- [Admission, overload and recovery](stage-74e-r25a/capacity.jsonl), [process capacity reproduction](stage-74e-r25a/capacity-process-repeat.jsonl) and [cooperative executor shutdown](stage-74e-r25a/shutdown.jsonl).
- Middle-offset samples by sort and count for [R1](stage-74e-r25a/middle-r1.jsonl) and [R2](stage-74e-r25a/middle-r2.jsonl).
- Use the installed accepted R2 Python to run [the Windows matrix](../../scripts/qualify_scheduling.py) against the frozen measurement input and a private logs directory; add **--focus** for the adjacent comparison. [The capacity and midpoint helper](../../scripts/check_scheduling.py) accepts **capacity** or **middle**. Run **middle** with each installed build and set **--build** accordingly. The calling harness owns disposable copies; the private benchmark-server entry point is called by the harness on those copies.
