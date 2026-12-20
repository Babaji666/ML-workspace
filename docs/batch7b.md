# Batch 7B · Disposable profiling worker

**Decision: retain inline production behavior and defer worker integration.** The worker isolates profile CPU work sufficiently to improve Explorer responsiveness on this laptop. Shared admission, service time and recovery evidence do not support activation.

## Method and identities

Baseline checkout `aaaebbc7601966870ad5fca729fdd95a9f347698`. Both arms used the Batch 7A installed wheel from `f37060522d13d249270faa281d3295d9f74c00d7`, SHA-256 `fa59fda7ad1e936582a9ce9ef510d0083c65e18c45ba82c7a0597dcaddf18174`, with the same existing Windows Python 3.12 dependency environment. Only the disposable adapter selected packaged ProfileSupervisor. The controls and measurements are in `.cache/stab-batch7b/` (`trial.py`, `seeded.py`, raw JSONL, `controls.py`, `restart.py`, test output). Both arms used fresh schema 5 workspaces and the same synthetic CSV bytes. Loopback was confined to port 18847.

The repeated trial used inline, worker, worker, inline order on battery with Balanced power, the existing near-cap generators (104,857,600 tall bytes and 104,857,371 wide bytes), and a separate varied 50,001-row input. Each cell issued 100 real Explorer HTTP requests. Each pair column below gives the two blocks in chronological order within its arm. HTTP durations include upload or transfer, admission and service. Mixed means one tall profile plus one near-cap wide import. The first experiment used empty Explorer run lists. Self-review added the populated 25-run experiment with explicit observation of candidate admission and a third contender. Host background load, temperature and battery charge vary; measurements are scoped to these cells. Some auxiliary probes overlapped the first matrix.

| Workload | Inline p50 / p95 ms | Worker p50 / p95 ms | Inline / worker HTTP seconds |
|---|---|---|---|
| idle × 0 | 3.67 / 7.81, 3.32 / 5.25 | 3.62 / 6.90, 3.59 / 6.61 | — / — |
| tall × 1 | 36.27 / 57.67, 36.32 / 61.16 | 4.28 / 6.29, 4.01 / 5.89 | 20.94, 18.86 / 19.39, 21.56 |
| tall × 2 | 98.92 / 165.66, 83.40 / 131.17 | 5.17 / 8.14, 4.19 / 5.90 | 39.47+39.49, 39.65+39.67 / 23.32+23.38, 22.86+22.79 |
| wide × 1 | 11.66 / 19.31, 11.31 / 21.15 | 4.11 / 5.89, 3.57 / 5.64 | 6.01, 5.20 / 6.65, 7.13 |
| wide × 2 | 32.07 / 48.25, 18.94 / 32.33 | 4.30 / 5.94, 4.21 / 5.89 | 11.33+11.29, 8.30+8.30 / 7.30+7.28, 7.17+7.27 |
| mixed × 2 | 49.19 / 90.64, 52.69 / 71.46 | 6.86 / 10.32, 6.90 / 8.48 | 24.19+25.02, 16.93+17.73 / 21.33+3.94, 21.99+3.89 |
| varied × 2 | 4.31 / 6.49, 3.13 / 5.48 | 3.98 / 5.63, 3.99 / 5.76 | 0.19+0.18, 0.13+0.12 / 1.41+1.41, 1.28+1.32 |

All 40 expected HTTP operations completed with 200 (36 profiles and four imports). Zero queued, refused, cancelled or timed out within these measured cells. Small varied profiles were materially slower in workers. The startup/transport cost is included in the user-observed time; an isolated causal breakdown is unmeasured.

The populated Explorer pair used 100 requests per cell and completed both expected profiles with HTTP 200.

| Two-profile workload | Inline Explorer p95 | Worker Explorer p95 | Worker HTTP duration |
|---|---:|---:|---:|
| Tall | 196.20 ms | 6.94 ms | 23.06 / 23.05 s |
| Wide | 112.15 ms | 8.48 ms | 7.17 / 7.13 s |

Both measured worker cells pass the original ≤100 ms requirement. A separate third contender returned 503 with Retry-After 1 in each worker cell. Three solo tall requests per arm yielded medians of **21.21 s inline and 21.98 s worker**, both failing the original <11 s gate. Repeated blocks began with 43–44% battery charge, 4–15% host busy and an ACPI proxy of 34.1–40.1°C. AC comparison and matched idle and artifact-readiness qualification remain open. The 256-column load cells do not qualify the 16,000-column Dataset Inspector workflow (S7-022).

## Scientific, resource and recovery findings

Production resolves the registered immutable snapshot through `verified_dataset_path` before `profile_csv`. The candidate pins the file, checks the dataset digest, binds the result to version, parser, job UUID and generation, and verifies a bounded spill before transfer. The unchanged histogram route returned identical bytes for both tested 10-bin queries. Exact response digests were compared across arms. The small parity fixture also exercised signed zero, subnormal, missing, quoted multiline and Unicode fields. Four invalid direct inputs (ragged row, duplicate columns, empty input and invalid UTF-8) failed in both arms, with different exception types/messages. The experimental adapter maps integrity errors to 500, deadline to 504 and busy to 503 with Retry-After 1. Exact public error parity for all corrupted historical snapshots remains open.

The harness budget is 5 GiB memory and 1 GiB scratch, with 128 MiB and 256 MiB headroom respectively. Per worker the reservation is 96 MiB + 16N + 1,024C, spill is 4,096 + 6H + 264C and transfer memory is 16 MiB + 6H + 128C (input bytes N, columns C, UTF-8 header cost H as defined in the implementation). Each near-cap worker reserved 1,778,387,968 bytes tall or 1,778,643,376 bytes wide, about 3.31 GiB for both slots before parent and transfer costs. Two profiles reserved 9,932 bytes of tall spill or 154,328 bytes of wide spill. Verified bodies were 545 bytes tall and 30,941 bytes wide. Paired worker service was 23.03–23.04 s tall and 6.95–6.99 s wide. The Windows Job Object constrains child commit; the supervisor accounts separately for parent private commit and verified transfers. Reservations are estimates, not observed allocations.

A two-second process observer sampled the application and its distinct Python descendants by PID and creation time. The sampled simultaneous aggregate maxima were 139.91 MiB private commit, 696 handles and three processes (parent plus two workers). The sum of the highest observed CPU counter per process identity was 422.11 CPU seconds over the matrix. This is a lower bound: short-lived processes, the final portion of a worker lifetime and between-sample peaks can be missed. The launcher, independent observer and harness driver overhead outside the application tree are excluded. The in-process HTTP client is included in the parent. These are process counters, not system-wide memory pressure or exact per-job CPU measurements. In the full repeated trial both worker sessions removed their results and left only the conventional lock file before disposable-root cleanup.

Two supervisors concurrently admitted four synthetic reservations. Each enforces a two-slot local limit and has zero waiting slots. A busy workspace refused 100 consecutive retries while both slots were held. That behavior establishes bounded refusal, but it supplies neither shared ownership nor a fairness guarantee. No queue experiment or policy change. There is no worker queue residence time; executor dispatch and socket latency remain part of HTTP time. Verified production-wide capacity cannot be inferred by summing local available slots.

14 installed worker tests passed, covering wrong digest, input replacement, spill corruption/truncation, stale and duplicate completions, crash, failed startup, timeout, deadline clock jump, saturation, resource refusal, transfer abandonment and restart cleanup. An abrupt disposable controller exit after Job Object binding was observed through a retained process handle, and a separate controller exit interrupted a live transfer lease. A new supervisor recovered the trial sessions in both cases. The initial cleanup assertion included the persistent workspace lock file; corrected inspection separately verified its name and the absence of trial sessions. No evidence here qualifies interruption before OS job binding, durable global reservations, all handle lifetimes or whole-host restart. Never reclaim a slot on a missing PID or a lost acknowledgement. Separate IPC probes rejected a 4,097-byte frame and a malformed frame within the control bound, releasing both leases without spills. Controlled shutdown stopped one active worker and drained both leases. A separate client disconnect let admitted work finish and left zero active work, transfers or spills. Loopback listener and trial roots were absent after completion.

Prior packaged tests recorded 136 pairs over 1,901 s and measured a client disconnect with the transfer lease retained until closure. Preserve prior memory refusals, AC/battery variation, unmatched idle bands and earlier tall failures. The historical soak is evidence for that candidate, not a new 30-minute same-build run. Native Windows disk exhaustion, suspend/resume and sustained simultaneous large transfers remain open. Separate Registry remediation remains open (AUD-006).

## Review and next decision

The technical case for further work is limited to a separately approved ownership/admission and error-contract decision. Reject unbounded queueing, a looser memory budget, and counting refused expected jobs as responsiveness passes. The worker cannot make the tall service-time gate pass simply by moving the same computation out of the API process. No production API, scheduler, storage or activation changes were made.

Self-review moved from **6.84 to 7.68/10**. Measured weight was 95/95 applicable (95/100 total). UI/accessibility was inapplicable to the unchanged UI. Scores assess this experiment, not release readiness.

| Dimension | Initial → revised | Evidence and remaining deduction |
|---|---|---|
| Functional | 7 → 8 | Both expected jobs counted, supplemented with a populated Explorer and third contender. Cross-workspace policy still fails. |
| Scientific | 8 → 9 | Exact bytes across tall, wide, varied and boundary data. Malformed-input errors differ. |
| Security | 6 → 6 | Pinned inputs and recovered process handles. No proof across the process creation-to-binding gap. |
| Recovery | 6 → 7 | Added abrupt controller exits at binding and transfer. No durable global reservation recovery. |
| Testing | 7 → 9 | Added repeated blocks, negative controls and a populated-workspace workload. Native disk exhaustion and host suspend remain open. |
| Architecture | 7 → 7 | Existing component reused; per-instance authority cannot impose a host-wide limit. |
| Performance | 6 → 7 | Repeated raw p50/p95 and a controlled solo median. Slow tall service and small workloads remain material. |
| Compatibility | 7 → 7 | Installed wheel and exact successful bodies; public error and busy semantics still need an owner decision. |
| Documentation | 7 → 9 | Source, fixtures, adverse results, resource and measurement limits recorded. Raw evidence is local. |

Reviewed rollback consists of reverting this documentation checkpoint. Raw logs and scripts are local ignored evidence. Release, owner refresh and Stage 9–11 gates remain blocked.
