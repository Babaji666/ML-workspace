# Batch 7A targeted qualification

Batch 7 at `6f74102` is accepted as a partial checkpoint. Production release and owner refresh remain blocked.

## Chromium failure dispositions

| Batch 7 failure | Cause and Batch 7A disposition |
| --- | --- |
| 360 px light | The browser scrolled the focused Inspect button into view at its original width. Its width grew when its label became Inspecting, extending to 340.97 px against a 327 px scroll viewport even after 500 ms. The action now reserves space for either label. |
| 360 px dark | Same cause and correction. Focus and table scrolling are retained. Adjacent regressions cover keyboard activation, retry, restored focus, 320 and 390 px widths, and 200% CSS zoom. |
| Stage 7 validation context | Archived RC6 records genuinely lack recorded predictions. The qualification test also searched inside a collapsed Selected run section. The corrected test opens that section, pins the approved Wine tree and validation row 25, checks prediction and export references, and verifies Back. The installed UI journey uses verified recorded evidence and a metadata-only Playground GET fixture. The production evaluator startup and live inference journey remain gated. |

The first narrow-width self-review exposed an additional 390 px failure after pointer interaction followed by programmatic focus and Space. The focus-style heuristic did not always scroll the partially visible element. Activation now reveals the control, and keyboard focus retains its normal reveal behavior. Red evidence is in `geo-red.txt`, `red.txt`, and `act2.txt`. The formatting failure is recorded in `format-red.txt`. The Ruff fix preserves the assertion AST.

The disposable recorded Wine fixture bound run `a32048212f3f44e9b3ba574bfb1b2245` to validation row 25, prediction digest `e30fc901ec224519244a70beb56dcbd8508d6cc347f480b9fb6fd35df34a18c1`, and export digest `6d3ff0fc3151df0c63d619479e8c70416bb45a0f974bc1f953043ad74d98cd2b`. The harness checked artifact bytes, dataset identity and five metadata bindings, blocked model loading and prohibited write requests. The separate RC6 probe retained unavailable predictions, missing row refusal and the existing Playground refusals. Fixture navigation supplies UI evidence only.

## Installed candidate

Packaged from clean Git archive `f37060522d13d249270faa281d3295d9f74c00d7` via the offline sdist. Installed into a disposable venv using the existing dependency site-packages. The wheel is `ml_workspace_local-0.2.0rc7.dev1-py3-none-any.whl` with SHA-256 `fa59fda7ad1e936582a9ce9ef510d0083c65e18c45ba82c7a0597dcaddf18174`. The sdist SHA-256 is `ac1076d110ac7c0041b9dfc5d48109558eaf3ead9f5e86edfc520f3d76cc1c00`.

56 focused Python and 19 installed Chromium tests passed. TypeScript, Prettier, Ruff lint and Ruff formatting passed (97 Python files formatted). The served, installed and freshly rebuilt assets matched (14 files, 115.99 kB gzip entry against 120 kB). Confirmed 71 package members against source and install, schema 5 on disposable storage, and OpenAPI parity with Batch 7 after sorting the same status enum. At 360 px the button's right edge was 322.27 px against 327 px in both themes immediately and after 500 ms. At 390 px the edge was within the test's 1 px subpixel tolerance.

Raw results are under `.cache/stab-batch7a/`, including `verified/` for final candidate evidence. The initial final-candidate inventory script compared obsolete Vite hash filenames literally. The corrected verifier checks the asset inventory and bytes against committed source and the independent rebuild, and checks non-static members against the preceding disposable wheel.

Batch 7 performance results still govern release. Dense Registry remains above 15 ms p95 at 43.18 and 45.35 ms. Deep Explorer remains above 32 ms at 40.32 ms. Two inline profiles reached 314.74 ms tall and 160.77 ms wide against 100 ms. One instrumented tall profile took 21.80 s against the 11 s gate, with the required median still unqualified. Batch 7A did not rerun that matrix. Human accessibility, native browser zoom, independent evaluation and mandatory runtime qualification remain open.

## Profiling scheduling proposal for separate approval

The current API verifies the immutable snapshot path and calls `profile_csv` inline. The inactive `ProfileSupervisor` already pins inputs, limits active workers to two, reserves memory and spill capacity, checks identity and bounded results, times out workers and handles shutdown and orphan cleanup. Its existing budgets include a preliminary 96 MiB plus 16 times snapshot bytes per worker before shape and transfer accounting. Prior disposable installed spill comparisons reached 4.41 versus 155.98 ms on external power and 6.13 versus 175.39 ms on battery. Those measurements justify a matched feasibility trial. Batch 7 measured the current inline pressure separately.

1. Compare inline and inactive worker using the same installed builds, fixtures and power modes. Cover idle, one profile, two profiles, profile with import, sustained contention, disconnect, timeout, cancellation and interrupted controller restart. Include tall/wide and boundary/error fixtures.
2. Keep admission bounded. Start with the existing two active slots and explicit busy handling. Evaluate a short, FIFO wait only if needed and separately compatible with the API contract. Test repeated contenders from distinct workspaces and low-cost reads under load. Require progress or explicit refusal within the configured deadline, with no unbounded wait or starvation.
3. Bind each reservation to exact job, dataset/snapshot identity and process generation. Keep memory, spill and result-transfer reservations until confirmed exit and cleanup. On interruption, reconcile using verified process ownership rather than a PID alone. Conflicting evidence must retain capacity. Reject stale results, preserve request cancellation semantics and require zero leaked processes or scratch after confirmed recovery.
4. Record request p50/p95, queue and service time, CPU time, private/peak memory, spill and transfer bytes, handles and cleanup on paired repeat runs. Require Explorer p95 at or below the original 100 ms in both two-profile workload cells, exact scientific and error parity across supported fixtures, and the existing service/resource budgets. An apparent responsiveness win does not qualify a worker that misses parity, recovery or admission gates.

Any change to production admission and any worker integration or activation requires separate approval. Registry remains a separate decision. Rejected Registry index migrations remain rejected.

## Self-review and rollback

Weighted self-review for this checkpoint moved from 8.40 to 8.95/10, with evidence sampled across all 100 rubric weight points. Scores are scoped to the assessed corrections. Independent validation and release qualification remain separate.

| Dimension | Initial to revised | Basis |
| --- | --- | --- |
| Functional | 8 to 9 | The 390 px activation gap was reproduced and corrected. Live Playground execution remains outside the fixture. |
| Scientific | 9 to 9 | Exact recorded references and artifact bindings verified. Independent evaluation remains open. |
| Security | 9 to 9 | The limited probe preserved refusal paths and blocked model loading and writes. Runtime isolation remains open. |
| Reliability | 8 to 9 | Retry restores visible focus across tested narrow sizes and CSS zoom. Human checks remain open. |
| Testing | 8 to 9 | Added an assertion before retry to catch the mixed pointer/keyboard activation defect. Browser evidence is Chromium only. |
| Architecture | 9 to 9 | Scoped styling and existing table actions. The scheduling design awaits review. |
| Performance | 8 to 8 | Verified bundle size and unchanged backend source. No new latency measurements. |
| Compatibility | 9 to 9 | Package and OpenAPI parity, schema 5 and archival refusals. Environment reused installed dependencies. |
| UX and accessibility | 7 to 9 | Both original clips corrected, with keyboard checks and visible focus. Native zoom and assistive technology remain unmeasured. |
| Documentation | 8 to 9 | Preserved the failure, candidate manifest, scope and local rollback. Raw evidence is machine-local. |

To roll back this checkpoint locally, review and revert the documentation commit, `f370605`, `8acb0fc`, `a933c1d` and `2abd31b` in reverse chronological order. Inspect each revert and verify the restored bundle before further qualification. Frozen refs remain at `e2efaf9bbd23c7a683b477784b4d9ceada81c1b0`. Owner service changes require separate approval.
