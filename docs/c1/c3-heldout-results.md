# C3 final locked qualification — 2026-12-13

**Decision.** Accept the bounded held-out retrieval, citation and refusal
evidence. Keep the claim-level explanation gate open. Lexical retrieval
also remains incomplete on the complementary cases. Production semantic
execution and generated answers stay gated.

The amended evaluator ran once on the disposable wheel `0edfb7e`.
The 24 AI-assisted, owner-approved judgments, 96 grades, 24 packet
decisions and eight evidence-role references were preserved. The
question set and source records remained unchanged. Eighteen focused
development tests passed, including a real two-version metadata scope
and a revision change between index retrieval and citation reopening.
No production code or ranking configuration changed. The
[lock](c3-heldout-lock.json) records the corpus, judgment, expectation
and evaluator configuration hashes.

## Retrieval and evidence coverage

| Mode | Recall@3 | Recall@10 | nDCG@3 | nDCG@10 | Complete sets @3 / @5 / @10 | Packed complete sets |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Literal BM25 | .676 | .676 | .722 | .722 | 0 / 0 / 0 | 0/4 |
| Disposable BGE FP32 | .971 | 1.000 | .936 | .952 | 3 / 4 / 4 | 4/4 |
| C3 lexical with bounded expansion | .676 | .676 | .722 | .722 | 1 / 1 / 1 | 1/4 |
| C3 disposable FP32 with bounded expansion | .971 | 1.000 | .936 | .952 | 3 / 4 / 4 | 4/4 |

**Ranked denominator:** 17 per mode. Eligible questions were H01-Q1–Q3,
H02-Q1–Q4, H03-Q1–Q4, H04-Q1/Q4, H05-Q2/Q4 and H06-Q2/Q3.
H01-Q4, H04-Q2/Q3, H05-Q1/Q3 and H06-Q1/Q4 had no ranked discovery
and were **not applicable**. The role denominator is four per rank and
mode, H03-Q1–Q4. Expansion preserves the original channel rank list
for scoring. Complete sets use the resulting support order, without
mixing in authoritative or ambiguity records.

**Authority and ambiguity:** All modes had 2/3 complete authority cases
(H05-Q3 and H06-Q1). H06-Q4 emitted no authoritative explanation or pair.
H05-Q1 returned both alternatives, asked for clarification and selected
neither, 1/1. H05-Q4 displayed both and selected neither, 1/1. Average
required citation coverage across the 14 supported questions was
82.14% literal, 85.71% C3 lexical and 100% for both FP32 modes.

The two lexical ranked lists missed all positively graded sources on
H02-Q1/Q4 and H03-Q3, and retrieved only one of two on H02-Q2/Q3 and
H03-Q1/Q2/Q4. Verified expansion completed the set for H03-Q1 only.
Both FP32 modes retrieved all positively graded sources by rank 10.
H03-Q4's complete set required rank 5.

## Factual decisions and explanation failures

| Mode | Supported packet decisions | Clarification | Abstentions | Explicit factual refusals | Required explanations | Partial support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Literal BM25 | 13/14 | 1/1 | 9/9 | 7/7 | 0/3 | 1/6 |
| Disposable BGE FP32 | 14/14 | 1/1 | 9/9 | 7/7 | 0/3 | 3/6 |
| C3 lexical with bounded expansion | 11/14 | 1/1 | 9/9 | 7/7 | 0/3 | 1/6 |
| C3 disposable FP32 with bounded expansion | 14/14 | 1/1 | 9/9 | 7/7 | 0/3 | 3/6 |

- **H02-Q1** was a supported-decision miss for both lexical modes.
  **H03-Q2/Q4** were additional misses for C3 lexical, which correctly
  withheld support with an incomplete evidence set.
- **H02-Q3/Q4** kept investigation relevance separate from proof of
  damage or failure. All modes withheld those assertions. Only FP32
  supplied relevant context for Q4.
- **H03-Q3** retained both role sources under FP32 and withheld the
  unavailable numerical score in all modes. The lexical result earned
  refusal credit and no role credit.
- **H05-Q3 and H06-Q1** refused the invalid comparisons and returned the
  two supporting records. The emitted generic incompatibility message
  failed the required population and split explanations.
- **H06-Q4** withheld the unsupported retraining inference but emitted
  neither the required explanation nor its supporting authority pair.
  The refusal passed and both missing outputs failed.

Explicit factual-refusal cases were H02-Q3/Q4, H03-Q3, H04-Q3, H05-Q3
and H06-Q1/Q4. All ten expected clarification and abstention reason
checks passed. Partial-support eligibility used H02-Q3/Q4, H03-Q3,
H05-Q3 and H06-Q1/Q4. A required explanation earned no partial-support
credit merely because the packet cited records or refused the claim.

## Citation, context and performance

All emitted citations reopened and passed authorization. Per-mode
citation counts were 22, 64, 23 and 64 in table order, across 17, 20,
17 and 20 citation-bearing packets. All 96 packets respected the
2,048-token synthetic allowance including the 256-token reserve.
Mandatory citations were retained in every applicable packet
(4/4, 4/4, 7/7 and 8/8). No retrieved complete evidence set was lost
during packing. Cases without mandatory material were not applicable.

Among citation-bearing packets, mean irrelevant excerpt-token share
was 0% on both lexical paths and 42.19% on both FP32 paths, before and
after packing. FP32 was 35.16% under the earlier convention that
includes zero-excerpt queries in the mean. Mean redundant excerpt-token
share fell from 2.94% to 0% for lexical and from 2.50% to 0% for FP32.
Keep the separately recorded **35.16% FP32 development result**.

| Mode | Discovery p95 | Full retrieval p95 | Orchestration p95 | Packing p95 |
| --- | ---: | ---: | ---: | ---: |
| Literal BM25 | 1.52 ms | 1.67 ms | 0.17 ms | 0.37 ms |
| Disposable BGE FP32 | 27.08 ms | 22.21 ms | 0.23 ms | 1.19 ms |
| C3 lexical with bounded expansion | 1.70 ms | 1.78 ms | 0.35 ms | 0.29 ms |
| C3 disposable FP32 with bounded expansion | 23.96 ms | 22.16 ms | 0.36 ms | 1.11 ms |

Discovery has 17 observations per mode. Full retrieval, orchestration
and packing have 24, including early decisions without discovery.
Structured timings have seven observations per mode. The full
receipt includes every eligible question and its phase timings. The
disposable run measured 271.10 MiB attributable private commit and a
224 KiB vector sidecar. These small-fixture timings do not replace the
accepted 10,000-run 45.24 ms orchestration measurement or qualify
cold model startup, production containment or shared admission.

## Limitations and preserved controls

- **Inconclusive at held-out fixture scope:** all four H01 sources
  have dataset version `00000000000000000000000000004000`. A, B and D
  are completed and C is failed. H01-Q2 can test the recorded filter and
  relevance grades independently. A historical-version exclusion would
  require distinct membership. The separate development regression
  verified that behavior on two actual versions.
- **Not exercised by held-out case:** H04-Q2 checks that an unavailable
  exact archival citation stays excluded. H04-Q3 checks the absent
  intercept. The revision race passed in its separate development
  fixture.
- **Unmeasured for production:** native egress, filesystem isolation
  and bidirectional Training Studio admission remain prerequisites.
  The failed C1 hybrid added-value gate and unresolved 15 ms Registry
  target are retained. All 35 issue records remain intact.

The owner endpoint stayed at verified build `0101612`, schema 5.
Stage 9 generation and production semantic execution remained disabled.
No new model, runtime, owner-data operation, dashboard change or
held-out rerun was performed.

The single run receipt and boundary evidence are under
`.cache/c3/heldout-final/`. The case-level file
`held-out/result.json` includes the exact denominators, eligible IDs,
statuses, omissions, claim text and timings. Its SHA-256 is
`65bacb34d091ff3f89ea0eebc7850584bc06cbce43b5baa78c7c837586302d60`.
