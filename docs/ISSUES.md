# ML Workspace issue register

All 32 prior records remain below. Three C1 findings bring the total to 35.
Earlier status summaries are historical. Later scoped decisions apply.

## Batch B1 disposition

- **AUD-004 / STAB-01C.1.** Exact-name lookups expose bounded, ordered
  pages of authorized choices. Ambiguous lookups still require selection
  of an exact identity. The existing packet offset bound applies.
- **STAB-01C.2.** Recorded recipe names and allowlisted aliases are
  searchable through the temporary lexical index. Recipe changes trigger
  index refresh. Search results and citation metadata retain their source
  types and original identities.
- **AUD-007 and UX-013 / STAB-01D.** Scientific citation inspection shows
  copyable constituent run IDs in order and the verified source
  fingerprint. The scientific finding and refusal remain on the answer
  screen. Live owner acceptance remains pending.

## STAB-01B final disposition

- **AUD-003 — Scientific evidence classification.** Remediated and qualified
  within the tested disposable installed-candidate scope. A
  verified compatible pair without authoritative pooled evidence returns
  `unavailable` and abstains, while preserving the cited observation and
  pooled-score refusal. Verified protocol conflicts retain `incompatible`.
  Raw version-1 packet consumers see the corrected state and reason.
  See the [verification checkpoint](checkpoints.md#stab-01b-scientific-evidence-classification).
  Live owner acceptance and qualification of a clean committed-source wheel
  remain pending. AUD-004 and AUD-007 remain open.
- **STAB-09 performance backlog.** Investigate repeated pooling evidence
  access in a separately authorized optimization task. All four instrumented
  runs recorded 32 SELECTs and 12 artifact reads per request. Candidate
  pooling HTTP p95 was higher in both measured legs. Host variability and
  causal attribution remain unresolved.

## STAB-01A final disposition

- **AUD-002 — Scientific question routing.** Remediated and qualified within
  the tested disposable installed-candidate scope. Live owner acceptance is
  pending. The browser regression distinguishes typed or contextual
  pooling, the dedicated scientific controls and an ordinary comparison.
  Typed pooling sends one deterministic packet with the ordered run IDs and
  zero legacy comparison requests. Conflicting scope or unsupported wording
  requires clarification. See the [verification checkpoint](checkpoints.md#2026-12-15--stab-01a-scientific-intent-routing).
  AUD-003 machine classification, AUD-004 resolution and AUD-007 presentation
  remain open.
- **Formatting maintenance before STAB-11.** The owner accepted the existing
  Ruff formatting failure in `tests/test_api_contracts.py` as a temporary
  baseline exception for STAB-01A. Resolve it in a separately authorized
  maintenance task.

## Stage 10 owner activation

The locked C3 comparison confirmed a lexical complementary-evidence
shortfall and three missing scientific explanations across all modes.
The explanation implementation correction passed fresh controlled cases.
Independent explanation qualification and the historical 0/3 result
remain open. The held-out FP32 irrelevant excerpt-token share was 42.19%
over 20 excerpt-bearing packets per FP32 mode. Context relevance remains
future work, with a separate 35.16% FP32 development finding. Lexical
complementary evidence completeness remains 1/4. The C4 disposable
integration verifies application behavior and keeps independent explanation
qualification open.
[C3 locked results](c1/c3-heldout-results.md) ·
[Scientific correction](c1/c3-scientific-explanations.md) ·
[C4 verification](c1/c4-results.md)

- **S10-002 — Hybrid added-value gate failed.** The selected hybrid matched
  FP32 across all 24 questions. FP32 scored .732 nDCG@10 and .750 Recall@10,
  with three of five complete sets at 10. Keep hybrid out of production
  defaults. Any later proposal must clear the recorded added-value gate
  on fresh, frozen evidence. [C1 results](c1/supplement-results.md)
- **S10-003 — INT8 changes embeddings across batch shapes.** The
  singleton-to-mixed-batch maximum component delta was 0.02262. Retain
  FP32. Requiring repeatable resource gain does not waive numerical
  integrity or held-out retrieval qualification.
  [Resource results](c1/supplement-resource-results.md)
- **S10-004 — Embedding runtime activation prerequisites remain open.**
  The disposable worker could read a synthetic file outside its assigned
  directory. Native egress and shared Training Studio admission remain
  independently unqualified. Require demonstrated least-privilege
  filesystem denial, descendant and brokered egress containment, and
  bidirectional admission with confirmed process-tree exit and durable
  recovery. Keep production embedding execution disabled.
  C2 qualified the sidecar and a disposable FP32 replay. It leaves all
  three activation prerequisites open.
  OS-cold latency, mostly cache-miss incremental updates and interactive
  retrieval at 100,000 documents remain unqualified. The controlled
  expansion pilot leaves general retrieval quality open.
  The read-only C4 inventory found no available qualified embedding guest
  or broker. Model-free integration can advance independently after review.
  [C2 boundaries](c1/c2-plan.md#activation-boundary) · [C4 decision](c1/c4-integration-decision.md)

- **S10-001 / AUD-001 — Stale managed launcher record blocks restart.**
  Remediated and verified with a disposable installed runtime. Owner acceptance
  remains pending. After an
  abrupt exit leaves `active.json` without its managed listener, Start refuses
  the existing marker and Stop cannot match it to a listener. The earlier
  archive and the recurrence during Stage 10 activation remain in
  `.cache/owner-review/active.stale-*.json`. Local recovery details are in
  [the owner activation record](owner-review.md#stage-10-activation).
  Managed recovery checks the canonical workspace and runtime, refuses all live
  recorded PIDs including reused ones, and checks workspace locks and exclusive
  loopback port availability. The launcher rechecks the marker before archiving
  it atomically. Refresh restores the previous recorded launch environment on
  rollback. Readiness presentation and live owner qualification remain open.

## Stage 9 stopping decision

- **S9-001 — Physical reconnection unresolved.** Offline activation blocked.
  The final default-route rejection preceded launch. The separate observer
  rehearsal and earlier 16 ms exit cannot be combined into a physical pass.
  Require the [same-run evidence and release checks](checkpoints.md#stage-9-stopping-checkpoint).
- **S9-002 — Native online isolation unqualified, deferred.** Keep the online
  allowlist empty. Separate authorization and proof of enforced outbound
  isolation for the runtime, descendants and brokered DNS are required,
  including attributable IPv4/IPv6 UDP controls and verified restoration.
  Offline monitoring cannot satisfy this gate.

## Original Stage 7 register

Resolved entries retain their verification evidence. Open entries record the work and acceptance evidence still needed. Approval of Stage 7.4e covers its bounded fixes and measurements. Other proposals below await separate owner approval unless an explicit existing decision is recorded.

The current register contains 26 unique IDs, S7-001 through S7-026. Six entries have verified acceptance within the indicated scope (S7-001, S7-002, S7-008, S7-015, S7-018 and S7-021). S7-003, S7-004, S7-005, S7-017, S7-020 and S7-022 retain outstanding scalability gates. S7-006 remains withheld by owner decision. S7-007, S7-009–S7-014, S7-016 and S7-019 remain open for their documented owners or follow-up work. Scoped acceptance does not waive live advisory, human accessibility, independent installation or participant evaluation. [Worker and dashboard review](performance/stage-74e-worker-remediation.md).

| ID | Severity and surface | Classification and evidence | Remediation and acceptance | Status, tests and reference |
| --- | --- | --- | --- | --- |
| S7-001 | High × Playground latency | Confirmed. The prior artifact query materialized 10,007 rows on a run with 10,000 unrelated artifacts. | Project registered evidence names with the existing index and keep metadata reads in one short transaction. Accept six relevant rows, no unrelated rows, full details preserved and unexpected parameters still refused. | Resolved by `62dadd1`. `test_inference_skips_unrelated_artifacts`, indexed query-plan traces and full regression suite. |
| S7-002 | High × inference evidence | Confirmed. Manifest and split were parsed twice and the snapshot had two CSV traversals. | Reuse parsed records and validate observed classes, ranges and parity in one incremental UTF-8 CSV traversal. Require complete width, count, digest and binding checks plus numerical parity. | Resolved by `62dadd1`. `test_inference_parses_manifest_and_split_once`, `test_inference_traverses_snapshot_once`, corruption and numerical suites. |
| S7-003 | Medium × stress memory | Confirmed. 7.4d recorded 108.76 MB traced Python peak. The traversal change reduces large text allocations. Remaining cap-size and multi-operation peaks depend on concurrency. | Repeat bounded evidence tests on larger hosts and mixed workloads before changing global admission or storage. Accept stable retained memory and a documented operational budget. | Open for production and broader resource qualification. The installed candidate logged 136 exact pairs over 1,900.391 continuously sampled seconds across a power transition. Separate two-worker peaks were 123.47 MB on external power and 123.73 MB on battery. Two prior attempts ended on admission refusal. Concurrent extreme outputs and a tighter host resource policy remain open. [Retention evidence](performance/stage-74e-worker-ui-qualification.md#continuous-retention-and-fault-recovery). |
| S7-004 | High × concurrent profiles and API responsiveness | Confirmed mixed-load slowdown. Two near-cap profiles raised the Explorer p95 from 4.13 ms to 207.43 ms in one in-process batch. The experiment did not isolate scheduler, CPU or storage contributions. | Measure mixed profile, import and read workloads independently before proposing scheduling. Accept responsive discovery, bounded work, lock safety and cancellation recovery. | Open for production. R1 reproduced parsing-only pressure. The disposable battery spill probe reached 3.74 ms with both profiles completed. The installed candidate reached 4.41 ms p95 versus 155.98 ms on external power, and 6.13 ms versus 175.39 ms on battery. It reached 8.53 and 11.76 ms under profile plus import. Both profiles completed in both power cells. The production operating policy and repeated idle envelope remain open. [Packaged loopback](performance/stage-74e-worker-ui-qualification.md#packaged-worker-over-real-loopback). |
| S7-005 | Medium × CSV import and profiling | Confirmed repeated sequential reads. The measured tall CSV fixture approaches the 100 MiB upload cap. R1 measured the 256-column and late-invalid cases. Attribution points to per-cell CPU work on the cached workload. | Instrument import spooling, publication, profile verification and histogram passes. Evaluate a same-descriptor hash and text parse if total read cost dominates. Preserve exact summaries, bin boundaries, integrity and cleanup. | Open. The installed private spill HTTP median was 12.989 s on external power and 21.810 s on battery. The exact inline observer experiment improved the tall median from 13.371 s to 12.412 s but missed the <11 s gate and did not improve the wide median. The current observer stays active. [Exact CSV experiment](performance/stage-74e-worker-ui-qualification.md#exact-csv-experiment). |
| S7-006 | High × logistic inference accuracy | Confirmed. The recorded logistic near-tie and extreme cases fail exact class or probability gates. | Investigate numerical reproducibility separately. Accept exact classes and 1e-12 absolute probability tolerance on the saved and adversarial fixtures before enabling. | Withheld per owner. Existing logistic training and reruns pass. [7.4a–b counterexamples](checkpoints.md#2026-12-07--stage-74a-b-numerical-inference-evidence). |
| S7-007 | Medium × framework and task support | Architecture limitation. Prepared model output and several UI contracts are classification-specific. | Add task-discriminated output contracts and typed input representations per adapter, with independent evidence and budget tests. | Open pending owner disposition. [Extension contracts](architecture.md#adapter-extension-contracts-for-future-stages). |
| S7-008 | Medium × large feature forms | Confirmed usability cost. The 256-field fixture took 204 consecutive Tab presses to reach its distant field. Correction and overflow checks passed. | Evaluate field groups and an error summary with focus retention when a qualified task needs wider forms. | Automated acceptance verified. R2.4 added field jump and linked errors with 13, 64 and 256 synthetic fixtures. Three keyboard interactions met the automated bound. Human screen-reader qualification remains tracked in S7-012. |
| S7-009 | Medium × workspace navigation | Enhancement. Cross-surface links can require reselecting a dataset, run or validation sample. | Validate addressable context, browser Back, keyboard handling and entity availability on the proposed journeys. | Open. [Navigation review proposal](navigation-proposal.md). Sidebar and command palette remain an open remediation requirement with separate owner review. |
| S7-010 | Medium × build identification | Confirmed ambiguity. The release and development distributions report 0.2.0rc6. | Agree on development build visibility and compatibility policy. Ensure the installed path and recipe fingerprint distinguish the two in preflight. | Awaiting owner-visible acceptance. Port 8010 serves verified build c82316e as 0.2.0rc7.dev1. The API and isolated rerun worker use the same installed wheel. Disposable refresh and rollback passed. The release checkout and its editable metadata are separate. [Owner review](owner-review.md#version-and-build-identity-proposal). |
| S7-011 | Medium × intermittent API latency | Suspected intermittent contention. A prior outlier crossed the Wine investigation trigger, while repeated same-build runs showed substantial variation. R1's ordinary Wine warm p95 stayed below 5 ms across the six blocks. | Compare equal builds and isolate CPU, storage and executor waits. Require reproducibility before attributing cause or declaring resolution. | Open. [7.4d repeated measurements](checkpoints.md#controlled-windows-measurements). |
| S7-012 | Medium × human accessibility | Verification gap. Axe, keyboard, responsive and theme tests pass in Chromium. | Run a real screen-reader walkthrough of critical workflows and record observations and outcomes. | Open. Human session unavailable. See accessibility matrix and archived verification results. |
| S7-013 | Medium × live dependency audit | Verification gap. Offline npm and dated cached PyPI outcomes are available. | Run a fresh advisory audit when network activity is authorized and resolve applicable findings. | Open during the freeze. See the Stage 7.4e qualification record. |
| S7-014 | High × independent installation and academic evaluation | Verification gap. Same-machine base/ML wheel checks are available. | Verify independent installation and complete the participant evaluation using the Stage 6 plan. | Open by owner decision. Stage 6 remains separate. |
| S7-015 | Medium × large artifact rendering | Confirmed. The 10,000-entry browser fixture mounted all 10,000 rows. | Keep ordered pages of at most 50 mounted rows, accessible keyboard paging, exact preview/download links and visible ranges. | Resolved for DOM growth by `ca6cd03`. Dashboard large artifact test. The legacy full route still transfers all metadata as its compatibility contract. The dashboard uses the accepted compact and server-paged route. Ordinary browser readiness remains separately tracked under S7-017. |
| S7-016 | Medium × discovery at 10,000 runs | Confirmed scale sensitivity. First and deep pages reached 35.90 and 56.86 ms p95 on the seeded fixture. The four-query budget still passes. | Profile exact count, sort and deep-offset work on representative workspaces. Consider an indexed order or additive cursor design only after attribution and owner review. Accept stable ties, exact totals, unchanged offset contract and quantified improvement. | Open for owner review. R2 measured 18.18–19.20 ms p95 on the original deep-page fixture against a 32 ms gate. The four-query budget and exact response checks passed. Owner accepted this measured scope at 8717dd2. Middle-offset evidence at 10,000 improved to 15.28 ms newest and 30.54 ms oldest with exact response bytes. A 200-run midpoint increase remains in final qualification. Persistent schema and public API changes require separate owner approval. |
| S7-017 | Medium × artifact transfer across Run Detail | Confirmed by the common full-detail request and R1 payload measurements. Client pagination bounds rendering and still receives every entry. | Review an additive compact detail and bounded artifact-page contract. Accept zero unrelated entries on compact paths, an exact total and stable order, and unchanged legacy detail, preview and download. | Functional compact detail and artifact pagination accepted at d025518. The 10,000-extra fixture used 1,250 bytes for compact detail versus 1,191,205 full. New external-power paired testing measured direct p95 82.7–96.1 ms versus 84.6–97.7 ms accepted compact, and in-app 57.8–61.8 ms versus 57.5–63.1 ms. Historical battery readiness remains open. Focus, bounded requests and direct/in-app behavior passed. [Paired browser evidence](performance/stage-74e-worker-ui-qualification.md#ordinary-artifact-readiness). |
| S7-018 | High × implementation approval gate | Confirmed. The previous checkpoint captured an initial baseline before edits and completed the full bands afterward. | Finish and commit the agreed baseline cells, raw observations, bands and safety invariants. Accept owner sign-off before the first production edit. | R1 baseline approved at f20782c. R2.3/R2.4 functionality accepted at d025518. At 4b00aa0 the owner approved only scoped UI refinements, an inactive worker candidate, exact CSV experiments and Dataset Inspector design. Production candidate integration, deadline and resource policy, parser changes, Dataset Inspector implementation and R3 require separate approval. |
| S7-019 | Medium × experiment catalog latency | Confirmed scale sensitivity in the original fixture. At 10,000 seeded experiments, the catalog reached 82.22 ms p95. The R1 many-experiment SQL replay identifies the catalog page statement as the larger cost region, with about 2.14 million VM instructions on that fixture. | Compare many experiments to one large experiment. Measure statement work for correlated run counts, exact counts, sorting and paging. Accept identical totals and order and material improvement outside the baseline band. | Open for owner review. R2 reduced original-fixture p95 to 10.73–11.66 ms and many-experiment page work to about 174,000 VM instructions. The single-large-experiment replay increased from about 90,000 to 170,000 page instructions. Persisted indexes require separate approval. |

| S7-020 | High × process worker result limit | Confirmed prototype compatibility gap. A valid 320,002-byte, 16,000-column CSV returns a 2,096,186-byte profile on the existing path and exceeds the prototype's 1 MiB cap. | Qualify bounded framing or a compatible exact-output spill design before selecting a cap. Include near-limit input dimensions and measured aggregate memory. | Open for production. The installed inactive candidate exactly recreated 626,019,156 bytes and preserved the 2,096,186-byte existing response. Real ENOSPC and scratch cleanup passed on a 128 KiB isolated WSL tmpfs. Native Windows exhaustion, host resume behavior and a supportable full-domain resource policy still need qualification. [Transport and resource decision](decisions/008-inactive-profile-worker.md). |
| S7-021 | Medium × transition contrast | The browser audit intermittently measured 4.22:1 on the active navigation link during theme startup. | Apply the active foreground and background together without interpolation. Keep shared tokens and layout. | Verified in the accepted 80-test Playwright run. The active state uses existing tokens without interpolation. Independent human accessibility remains open in S7-012. |
| S7-022 | High × wide Dataset Inspector | Confirmed. A 16,000-column exact profile of 2,096,186 bytes generated 336,340 page-wide Chromium nodes and about 44.3 MB post-render JavaScript heap with either worker transport. | Propose exact compact summaries, bounded column metadata and filtering, stable ordinals and on-demand histograms. Preserve full SDK response, exact statistics, snapshot identity and accessible navigation. Accept at most 50 mounted page rows, zero accidental full profile requests and measured memory and latency bands. | Partial. Browser paging and search bound rows and options on the installed candidate. Full-profile transfer and the bounded Inspector API remain open. [Browser checkpoint](performance/s7-022-browser-rendering.md). [Design and evidence](performance/stage-74e-dataset-inspector.md). |

## Review decisions

- **S7-001, S7-002, S7-008, S7-015, S7-018 and S7-021** retain their scoped verification or acceptance. Focused UI refinements and human accessibility still require separate review.
- **S7-003, S7-004, S7-005, S7-017 and S7-020** have new prototype measurements and retain the production or performance gates listed above. **S7-011, S7-016 and S7-019** retain their scoped latency or query findings. Schedule remediation only after owner review of the applicable data and thresholds.
- **S7-007 and S7-009** need separate decisions about extension scope and connected navigation. **S7-010** awaits owner-visible review on port 8010.
- **S7-012** needs a human screen-reader session or a named, owner-approved deferral. Automated keyboard and viewport results remain evidence for those checks.
- **S7-006, S7-013 and S7-014** follow the existing approved boundaries. Logistic inference stays withheld, live audit awaits network authorization, and Stage 6 independent installation and participant evaluation remain open.

The [R1 baseline record](performance/stage-74e-r1.md) links the per-workload evidence and review gates. Measurement completion leaves the corresponding product issues open.

## External audit follow-up

| ID | Severity | Priority | Classification and status |
| --- | --- | --- | --- |
| S7-023 | High when proxied | High | Local-access contract and remote exposure limitation. Qualified on 8010 at 8858fe3. Awaiting owner review. Interactive remote review requires separate approval. |
| S7-024 | Medium | High | API schemas, SDK typing and frontend contract alignment. Documentation-only batch qualified at 9c2267d and awaits owner review. Run detail and paired prediction success schemas remain open. |
| S7-025 | Medium | Medium | Scientific presentation and capability discovery. Enhancement pending approval. |
| S7-026 | Medium | High | Confirmed automated accessibility findings and build-disclosure layout improvements. Qualified on 8010 at 8858fe3. Awaiting owner review. |

### Stage 7 completion candidate

The owner approved a candidate-only deferral of S7-011, S7-012, S7-016, S7-017
and S7-019. Each issue retains its existing findings, failed target where
applicable and acceptance criteria. S7-025, S7-009 and the remaining S7-024
contracts are in the candidate's verification scope.

S7-024 measured pre-edit latency but missed the requirement to fix an
acceptance band before production edits. This candidate fixes its bands
in the pre-edit record. Profile worker safety gates remain mandatory
before activation. Wide-profile restrictions and CSV throughput targets
remain open for their affected workflows.

## Stage 8 follow-up

| ID | Finding | Acceptance and status |
| --- | --- | --- |
| S8-001 | Studio-trained models have versioned evaluation evidence, but paired comparison, verified reruns, Playground and explanations retain their previous qualification scope. | Open. Adapt the Studio evaluation contract to each analysis surface and qualify recipes independently. Preserve held-out exclusion and keep logistic Playground inference withheld. |
| S8-002 | Studio configuration, monitor hierarchy, learning curves, verified counts and analysis navigation have outstanding presentation improvements. | Open. Verify configuration grouping, observed resource and metric labels, and accessible journeys from successful training into analysis on desktop and mobile. |
| S8-003 | Stage 8 lacked direct Windows probes for memory exhaustion, deadline expiry and orphan prevention. | Targeted Windows probes verify refusal of a 512 MiB allocation under the Studio cap, supervisor expiry and new-job admission with an injected 1.5-second deadline, and actual worker exit when the owner process exits abruptly. The production deadline remains 120 seconds. Dedicated Ollama process-tree and shared admission qualification remain separate. |
