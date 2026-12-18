# Stabilization Batch 1 audit crosswalk

Baseline 2856cb7 on development/stage-7. This reconciliation covers all
38 independent UX findings, 10 Codex findings and 35 historical records.
Severity and observation qualifiers come from the original register.
Unspecified means the issue entry supplies no severity. Historical
measurements and acceptance thresholds remain in the original records.
Status reflects scoped source and checkpoint evidence, not live owner
acceptance or fresh qualification of every row.

Sources are the ignored master plan and independent audit register under
.cache/audit-review, the original AUDIT.md, [issue register](ISSUES.md),
[checkpoints](checkpoints.md) and [runtime freeze](runtime-freeze.md).
STAB-01A/B and B1 provide routing, pooling, ambiguity, lexical and citation
evidence. STAB-02 covers disposable launcher recovery. Stage 10D capture
leaves independent scoring open. Stage 11A is an isolated preview and
11B is fixture-only. Neither closes runtime findings. S8-001 extends
recorded classification comparisons and Studio navigation only.

Shared work groups are the Studio job observer and overview (UX-036),
comparison and verified Studio evidence (UX-008/015/019/021 and S8-001),
run metadata, logs and navigation (UX-004/016/017/020/024),
and citations (AUD-007/UX-013). UX-017 spans STAB-04 and 06.
AUD-001/S10-001 share launcher work, AUD-009/S10-004 share a gate,
and the contrast findings AUD-005/S7-021 cover different surfaces.

| Original ID | Original severity and qualifiers | Surface | Current disposition |
| --- | --- | --- | --- |
| UX-001 | Medium / observed | Run Explorer | Partial. Known recipe labels already normalized. Batch 3 reuses those labels for selection and keeps exact run identity. |
| UX-002 | Medium / observed | Run Explorer | Scoped installed verification. Explorer uses readable metric labels and retains raw keys and recorded units. Run detail retains exact values. |
| UX-003 | Evaluate / proposed | Run Explorer | Deferred optional sorting and filters. Existing chronology and comparison eligibility remain authoritative. |
| UX-004 | Medium / observed | Run Explorer | Implemented for failed Studio runs; recipe, target and seed disambiguate alongside ID and time. |
| UX-005 | Medium / observed labels; assistive technology untested | Run Explorer | Verified in installed Chromium. Selection names identify model, experiment and full run ID. Human assistive technology check remains open. |
| UX-006 | Evaluate / proposed | Run Explorer | Evaluated in Batch 2. Existing Run status counts already link to the supported status filters. No additional summary links. |
| UX-007 | Medium / observed | Compare | Implemented. Compact timestamp with exact disclosure and run ID copy. Existing ordered comparison routes retained. |
| UX-008 | Medium / observed | Compare | Partial; structured object differences and raw JSON, missing entries remain unrecorded; no inferred settings. |
| UX-009 | Low / observed | Compare | Delta direction, units and existing readable precision retained. Hover shows the exact recorded delta. Exact delta keyboard disclosure is unverified. |
| UX-010 | Pending / not confirmed defect | Compare | Verified one-page bounds and empty filters. Reproduced an inverted range from a stale offset and verified keyboard recovery to the first page. |
| UX-011 | Medium / proposed | Compare row inspector | Exact paired probability table and calibration caveat retained. Optional probability bars deferred. |
| UX-012 | Low / observed raw names | Row inspector | Deferred raw feature labels retained. |
| UX-013 | Medium / observed text | Row inspector | Partial. Scientific citations scoped to AUD-007. Prediction references retain existing disclosure and full copy. |
| UX-014 | Medium / proposed | Row inspector | Verified for shared probability tables, plus the decision-path explanation. The wording makes no calibration claim. |
| UX-015 | Medium / observed; cause unverified | Incompatible Compare | Implemented; insufficient configuration uses explicit unknown wording. Scoped browser regression. |
| UX-016 | Medium / observed overview; failure reason confirmed in logs | Failed run overview | Implemented; latest recorded ERROR on failed detail, logs link, no diagnosis inferred. |
| UX-017 | Medium / logistic withheld UI verified; failed-run destinations pending | Capability-aware run navigation | Partial. Existing Registry capability refusals passed the installed regression. No evaluator or runtime eligibility expanded. |
| UX-018 | Medium / failure and selected target observed; exact class counts and preflight behavior unverified | Studio admission / failed SGD | Partial. Studio states authoritative class requirements and preserves saved failure diagnostics. Preflight still verifies column names only. |
| UX-019 | Medium / observed presentation; functional impact unverified | Studio run configuration (failed and completed) | Implemented; Studio configuration, evidence registration and correct artifact family; no assertion of legacy requirements. |
| UX-020 | Low / observed; no scientific defect | Completed run overview | Implemented; explicit held-out test split. |
| UX-021 | Medium / observed raw labels, comma-separated feature list; proposed refinement | Completed run configuration | Implemented scoped structure, ordered features, friendly and original keys, raw exact values; no sentinel inference. |
| UX-022 | Low / observed label and artifact declaration | Prediction Explorer | Implemented. Prediction Explorer explicitly identifies the zero-based snapshot position. Row IDs unchanged. |
| UX-023 | Medium / observed controls; warning absence in retrieved text | Artifacts | Verified installed. Pickle download discloses execution risk and distinction from integrity while preserving opaque download. |
| UX-024 | Medium / observed sparse displayed history; cause and completeness unverified | Run logs | Partial; consistent readable and exact UTC timestamps with recorded-only logs, future events deferred. |
| UX-025 | Medium / duplicate display names observed; capability summary is proposed, not a missing backend contract | Model Registry list | Partial. Registry cards show original or rerun, recorded time and run ID from existing metadata. Two statements and zero blob opens verified. List capability states remain outside scope. |
| UX-026 | Medium / observed omission in extracted panel; verify visual/source contract and row binding before correction | Registry decision path | Partial. Installed synthetic traversal shows observed class and correctness from the bound row. Conflicting row, fitted reference and export rejected in the view. Owner row 25 and live inference remain unqualified. |
| UX-027 | Medium / displayed labels and differing identities observed; no incorrect digest computation established | Model Playground | Verified installed with fixture metadata. Playground names the numerical export hash; Registry retains separate fitted artifact identity. |
| UX-028 | Medium / observed limited metadata and generic filter label | Dataset library / linked runs | Partial. Exact version context in linked runs, including empty results; unneeded catalog request removed on deep links. Grouped version history remains deferred. |
| UX-029 | Medium / histogram behavior observed; additional statistics proposed | Dataset statistics / distribution | Deferred. Bounded profile, histogram and exact data-quality counts retained. No new statistical summaries. |
| UX-030 | Evaluate / absence observed in extracted text; source and visual verification pending | Dataset preview | Deferred. Existing bounded header and histogram contracts supply no paged raw rows. |
| UX-031 | Medium / observed numeric typing; role-aware UI proposed | Dataset modelling roles | Scoped wording implemented. Inspector identifies storage type and Studio requires explicit target selection; no inferred modelling roles. |
| UX-032 | Medium / limited list metadata observed; detail behavior pending | Experiment library | Partial. Existing run counts and exact experiment routes retained, with full ID available in the list tooltip. Extra group aggregates deferred. |
| UX-033 | Medium / individual controls observed; bulk controls proposed | Studio feature selection | Verified on installed fixtures. Bulk select and clear, source-ordered append, target exclusion and explicit rejection of bulk selection above 64. |
| UX-034 | Medium / observed in supplied images; source and contrast qualification pending | Chart export | Scoped fixture remediation verified on original light and dark PNGs. Theme-aware titles, boundary markers, exact table, gaps and compact log ticks covered. Dense overlapping series and broader device/export layouts remain unverified. |
| UX-035 | Medium / observed page content; visual and source verification pending | Studio saved evaluation | Verified scoped draft and saved-job distinction with immutable run identity and recorded recipe. Reusing a historical configuration remains a separate proposal. |
| UX-036 | Medium / observed mismatch; cause and persistence pending | Workspace summary after training | Implemented terminal refresh from observed job responses; cross-route and failed/cancelled browser regressions; restart and live owner reconciliation unverified. |
| UX-037 | Medium / observed message; proposed refinement | LLM Laboratory readiness | Partial. STAB-02 launcher recovery and Batch 2 readiness presentation verified on disposable candidates. Runtime eligibility, admission and live owner acceptance remain separately gated. |
| UX-038 | Medium / screenshot and owner navigation difficulty observed; existing sidebar scroll mechanics and CSS cause not independently tested | Global sidebar / selected-run navigation | Implemented and verified on the installed Batch 2 fixture. Nine primary links, sidebar scrolling, selected-run disclosure, normalized keyboard palette and stable late-response selection. Live and human checks pending. |
| AUD-001 | High | Stale owner launcher record (S10-001) | Verified disposable STAB-02 recovery; duplicate S10-001; live acceptance pending. |
| AUD-002 | High | Pasted exact IDs bypass packet into unrelated legacy score answer | Verified STAB-01A routing; installed qualification scoped; live acceptance pending. |
| AUD-003 | Medium | Compatible pair pooling refusal incorrectly reasoned `incompatible` | Verified STAB-01B sufficiency; 6B reduced pooling SELECTs 32 to 20 and preserved independent reopening. |
| AUD-004 | Medium | Three eligible exact-name matches silently truncated to two | Verified B1 exact-name paging and lexical coverage; live acceptance pending. |
| AUD-005 | Medium | Intermittent or measurement-sensitive chart slider contrast failure | Open and intermittent. Three matched dark-desktop baseline samples measured visible native track boundary, thumb and focus. Retain the historical failure. Other platform and rendering conditions remain unverified. |
| AUD-006 | Medium | Registry misses 15 ms target, host variance limits attribution | Open. Batch 6 reproduced the 15 ms miss on 10,000 runs. Batch 6A ordered and covering index trials still missed 15 ms dense p95 and regressed sparse listings. Both migrations rejected. 6C retained the failure without retrial. |
| AUD-007 | Low | Mobile citation duplication/fingerprint/exact-source discoverability | Verified B1 citation presentation; UX-013 wider scope remains. |
| AUD-008 | Medium | Explorer optional startup requests and wide-profile performance unmeasured | Partial. 6C confirmed 8 small / 7 wide requests and faster explicit constant-column profiles. Mixed responsiveness failed. Sustained qualification open. |
| AUD-009 | High for activation | Semantic/generation containment and admission unresolved | Blocked by runtime freeze, adverse containment and unqualified native/engine execution. Stage 11B fixture admission does not clear the gate. |
| AUD-010 | Medium | Independent scientific explanations historical 0/3 | Partial; accepted Stage 10D capture. Historical 0/3 remains; external reviewer and installed independent scoring pending. |
| S7-001 | High × Playground latency | Historical register | Verified scoped registered artifact query. |
| S7-002 | High × inference evidence | Historical register | Verified scoped inference evidence traversal. |
| S7-003 | Medium × stress memory | Historical register | Partial; retention measurements available; broader resource policy open. |
| S7-004 | High × concurrent profiles and API responsiveness | Historical register | Failed 100 ms mixed p95 in 6C. Prior spill controls remain experimental. Scheduling policy open. |
| S7-005 | Medium × CSV import and profiling | Historical register | Partial. 6C constant-prefix conversion reduction verified. Historical tall miss and full operating envelope remain open. |
| S7-006 | High × logistic inference accuracy | Historical register | Blocked; retain withheld logistic inference. |
| S7-007 | Medium × framework and task support | Historical register | Partial; S8-001 extends read-only classification, generalized task contracts separate. |
| S7-008 | Medium × large feature forms | Historical register | Verified automated focus/field jump; human accessibility open. |
| S7-009 | Medium × workspace navigation | Historical register | Partial. Batch 2 verified exact snapshot, experiment, ordered comparisons, Studio handoff and Back in disposable Chromium. Further contextual navigation and human qualification remain open. |
| S7-010 | Medium × build identification | Historical register | Partial STAB-02 runtime identity; owner-visible acceptance open. |
| S7-011 | Medium × intermittent API latency | Historical register | Unverified intermittent attribution; defer. |
| S7-012 | Medium × human accessibility | Historical register | Human screen-reader and usability walkthrough open. Automated keyboard, focus and contrast checks provide scoped fixture evidence. |
| S7-013 | Medium × live dependency audit | Historical register | Deferred fresh advisory scan. |
| S7-014 | High × independent installation and academic evaluation | Historical register | Blocked on independent installation and participant pilot. |
| S7-015 | Medium × large artifact rendering | Historical register | Verified mounted-row budget; legacy full transport preserved. |
| S7-016 | Medium × discovery at 10,000 runs | Historical register | 6C deep offset under 32 ms in synthetic blocks. Rejected join removal on damaged records. Other bands and owner review open. |
| S7-017 | Medium × artifact transfer across Run Detail | Historical register | Partial compact transfer accepted; remaining readiness/latency. |
| S7-018 | High × implementation approval gate | Historical register | Verified scoped approval gates; later worker and Inspector unchanged. |
| S7-019 | Medium × experiment catalog latency | Historical register | Partial accepted many-experiment improvement, other workload and review open. |
| S7-020 | High × process worker result limit | Historical register | Partial inactive spill candidate; production safety qualification blocked. |
| S7-021 | Medium × transition contrast | Historical register | Previous scoped transition contrast verification retained. The Batch 5 slider measurements concern a separate control. |
| S7-022 | High × wide Dataset Inspector | Historical register | Deferred separately approved Inspector design and wide qualification. |
| S7-023 | High when proxied | Historical register | Partial local security candidate; owner and proxied qualification separate. |
| S7-024 | Medium | Historical register | Partial API documentation; open contract follow-up. |
| S7-025 | Medium | Historical register | Partial. Batch 2 clarifies Studio and Registry journeys, readiness and unavailable analysis. Broader scientific presentation and model capabilities remain separate. |
| S7-026 | Medium | Historical register | Verified disposable accessibility/build refinement; owner and human checks remain. |
| S8-001 | Unspecified | Historical register | Partial; installed synthetic v1 multiclass and Studio comparison navigation verified. Reruns, Playground and explanations remain separate. |
| S8-002 | Unspecified | Historical register | Partial. Studio draft, monitor and saved validation presentation improved. Other training presentation and human qualification remain open. |
| S8-003 | Unspecified | Historical register | Verified scoped targeted Studio Windows limits; wider shutdown/admission separate. |
| S9-001 | Unspecified | Physical reconnection unresolved. | Blocked; retained routes and physical same-run reconnection gate. Keep adverse and inconclusive evidence. |
| S9-002 | Unspecified | Native online isolation unqualified, deferred. | Blocked/deferred; no native online isolation qualification. |
| S10-001 | Unspecified | Stale managed launcher record blocks restart. | Duplicate AUD-001; verified disposable STAB-02, live owner pending. |
| S10-002 | Unspecified | Hybrid added-value gate failed. | Deferred default; hybrid failed added-value gate. |
| S10-003 | Unspecified | INT8 changes embeddings across batch shapes. | Superseded as execution candidate by FP32; retained INT8 adverse parity evidence. |
| S10-004 | Unspecified | Embedding runtime activation prerequisites remain open. | Blocked; AUD-009 shares containment and admission gate. |
