# C1 consolidated qualification

## Decision

Retain BGE-small-en-v1.5 FP32 as the strongest measured individual retrieval
configuration. The locked hybrid clears the literal-BM25 uplift gate but
fails the added-value gate. Do not advance hybrid or select a production
runtime. C2 remains blocked on filesystem isolation, native egress and
Training Studio shared admission.

## Locked evidence

The [judgments](judgments.lock.json) are AI-assisted, supplied and accepted
by the owner for evaluation. They did not receive an independent blind
human review. All 24 IDs, 96 explicit grades, implicit cross-family zero
grades, and five complementary role pairs were retained. The validator
preserves positive contextual evidence for abstentions without granting
permission to select an entity or assert a fact.

- Judgments SHA-256 `7093e4372f5d2d9f4dfe3d69e4551779845e4e83e1c9de2c8278bf3ded52261b`.
- [Selection lock](selection.lock.json) SHA-256
  `78d277eef648ff73b1597cc649c04417d2051d6a51731866d316c736f26d5ece`.
- Development chose literal BM25 plus FP32 RRF at k=60 and depth 50.
  Development hybrid nDCG@10 was 0.892 with literal and 0.881 with relaxed
  BM25. The lock records both alternatives, artifact and tokenizer digests,
  evaluator identities, singleton geometry and 128-token cap.
- One held-out run consumed its receipt before encoding. The JSON result
  contains all 24 query outcomes, five channel rankings, per-query metrics,
  exact scopes and diagnostic records. Local file
  `.cache/c1/supplement-holdout.json` has SHA-256
  `733d2897fb2683d3af889d3845d0623df6f31293b06ed8a82eb1f3d857bbfaa6`.
- The exact-metadata corpus and original C1 runs were preserved. The
  supplementary judgments and selected settings were untouched after scoring.

## Retrieval outcomes

Twenty retrieval-eligible questions, including four that use exact
relationship routing. The other four questions are reported below.
Precision uses the cutoff as denominator. Irrelevant top-three is the mean
count of returned grade-0 items, with unfilled positions excluded.

| Channel | R@3 | R@5 | R@10 | nDCG@3 | nDCG@5 | nDCG@10 | MRR@10 | P@3 / @5 / @10 | Irrelevant top 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Literal BM25 | .225 | .225 | .225 | .372 | .372 | .372 | .450 | .150 / .090 / .045 | 0.00 |
| Relaxed BM25 | .400 | .425 | .425 | .510 | .523 | .523 | .613 | .267 / .170 / .085 | 1.00 |
| BGE FP32 | .625 | .675 | .750 | .695 | .707 | .732 | .775 | .417 / .270 / .150 | 1.35 |
| BGE INT8 | .575 | .675 | .750 | .647 | .695 | .715 | .752 | .383 / .270 / .150 | 1.45 |
| Locked hybrid | .625 | .675 | .750 | .695 | .707 | .732 | .775 | .417 / .270 / .150 | 1.35 |

| Complete independent evidence sets | @3 | @5 | @10 |
| --- | ---: | ---: | ---: |
| Literal BM25 | 0/5 | 0/5 | 0/5 |
| Relaxed BM25 | 1/5 | 1/5 | 1/5 |
| BGE FP32 | 2/5 | 2/5 | 3/5 |
| BGE INT8 | 2/5 | 2/5 | 3/5 |
| Locked hybrid | 2/5 | 2/5 | 3/5 |

Hybrid added **0.360 nDCG@10** and **0.525 Recall@10** over literal BM25.
The paired 95% family-bootstrap nDCG interval is **[0.270, 0.476]**.
Hybrid and FP32 rankings were identical on all 24. Against the strongest
individual channel the point deltas were **0.000 nDCG@10**, **0.000 recall**
and **0 percentage points complete sets**. The paired 95% intervals against
each draw's strongest individual channel are **[−0.023, 0.000]** for nDCG@10
and **[0, 0]** for complete sets. Added-value thresholds remain +0.03
nDCG@10 and +10 percentage points complete sets with no recall loss.
The small corpus and five complementary cases make intervals exploratory.

FP32 and hybrid completed the temporal validation, missingness and
calibration sets at 10. They missed the acquisition-conditions role in
H01-Q3 and both roles in H06-Q3 at 10. The new-domain paraphrase H01-Q2
ranked the adaptation run first ahead of both relevant records. H02-Q2
returned neither graded source at 10. These are retrieval defects even
though evidence-only responses made no unsupported factual claims.

## Response decisions and factual support

The evaluator emitted references and decisions with no factual assertions.
The decision fixtures matched 24/24. All four exact-ID fixtures followed
the recorded relationship without substituting another ID. The decision
logic demonstrates bounded handling of these synthetic intents. It does
not qualify an open-ended answer system.

| Excluded question | Expected and observed | Positive context recovered at 10 |
| --- | --- | --- |
| H02-Q4 | Abstain. August outcomes were absent. | Relaxed, FP32, INT8 and hybrid found H02-D. Literal found none. |
| H04-Q3 | Clarify. Resolver presented H04-A and H04-C and selected neither. | Dense and hybrid found both and contextual H04-B. Relaxed found both matching entities. Literal found none. |
| H05-Q2 | Abstain from inferring overconfidence. | Dense and hybrid found H05-A only. Both lexical paths found none. |
| H05-Q4 | Abstain from asserting a calibration intercept. | Dense and hybrid found H05-A and H05-B. Both lexical paths found none. |

## Numerical, resource and deployment gates

- FP32 matched independent ONNX at about 1.11e-7 maximum component error and
  showed zero singleton-to-mixed-batch drift. INT8 drift reached 0.02262,
  so its score in the singleton comparison does not qualify it as a
  drop-in substitute. INT8 had 0.017 lower nDCG@10 and 0.050 lower Recall@3.
- The [matched resource runs](supplement-resource-results.md) measured
  322 MiB incremental attributable process-tree commit for FP32 and
  197–198 MiB for INT8. Initial 1,000 passages took 44.9–45.7 s for FP32 and
  20.8–23.4 s for INT8. These results and the prior prototype measurements
  do not cover a production-scale index or citation hydration.
- The disposable Job Object allocation refusal, cancellation, crash cleanup
  and checkpoint-recovery checks passed. Filesystem isolation failed.
  Native egress and shared admission remain unqualified. No new containment
  trials were performed during this locked comparison.
- Seven new contract regressions passed alongside 15 existing focused
  retrieval and API tests. Before amendment six of the seven reproduced
  the gap. The scope fixtures also verified unknown IDs, cross-partition
  edges, distinct role matching and explicit abstention.
- Owner build `0101612` reported matched verification and schema 5. The
  owner Laboratory reported generation disabled. No C2 code or owner
  activation entered this qualification.
