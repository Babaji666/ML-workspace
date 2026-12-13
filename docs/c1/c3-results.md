# C3 qualification checkpoint — 2026-12-13

The C3 internal implementation began at `2a114ed`. The final disposable
wheel is `0edfb7e` with SHA-256
`e7ce9683b08fb3a5e198eb20343e8302b544040615f13154dd348222122e0d1b`.
The baseline and blind fixtures were frozen at `f066c66`. The extended
development measurement method is `27b955c`. C3 implementation and
development qualification are complete within the measured scope. The
held-out release gate awaits owner-reviewed judgments and scoring approval.

[Internal contracts](c3-contract.md) · [Qualification freeze](c3-freeze.md) ·
[Blind worksheet](c3-owner-review.md) · [Judgment template](c3-review-template.json)

## Development relevance and evidence coverage

The 24 development questions use AI-assisted synthetic judgments. The
structured fixture exercises decision handling with declared evidence.
Production-equivalent structured and lexical services are also exercised
separately against schema-5 fixtures. This is not independent relevance
review or a new qualification of scientific claims. The development
evaluation includes four relationship cases.

| Channel or route | Recall@3 | Recall@10 | nDCG@3 | nDCG@10 | Complete sets @3 / @5 / @10 | Correct decisions |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Literal BM25 | .523 | .523 | .543 | .543 | 0 / 0 / 0 | 21/24 |
| Disposable BGE FP32 | .750 | .773 | .700 | .712 | 3 / 4 / 4 | 24/24 |
| C3 lexical and verified expansion | .545 | .545 | .560 | .560 | 1 / 1 / 1 | 19/24 |
| C3 disposable FP32 and verified expansion | .750 | .773 | .700 | .712 | 3 / 4 / 4 | 24/24 |

Every channel made the expected decision on all seven controlled
clarification or abstention cases. All emitted citations reopened, and
the targeted regressions withheld denied, deleted and stale evidence.
Lexical retrieval missed two morphology/paraphrase cases and three
complementary cases in C3. Requiring both roles correctly withheld claims
when retrieval supplied only part of a set. The FP32 development route
retained all four sets at rank 5 during packing. The lexical route
preserved its one retrieved set. The lexical result falls short of the
strongest development channel. Lexical remains the discovery default.
No RRF or retrieval activation claim follows from this evaluation.

Under the matched synthetic context allowance of 2,048, including a
256-token reserve, mandatory span retention was 100% whenever required
spans were present. Across the 24 development cases, source-local and
citation deduplication reduced mean redundant excerpt-token share from
2.08% to 0%. Mean irrelevant excerpt-token share was 0% for the lexical
routes and 35.16% for both FP32 routes, before and after packing. Those
figures characterize the small fixture and do not imply general precision.
Compact field selection preserved qualifying text and did not remove
additional irrelevant FP32 excerpts at this allowance.

The held-out 24 questions and scores remain separate. The judgment
template contains no proposed grades or rankings. An attempted held-out
run without approved hashes was refused before scoring. The final
development configuration hash is
`7bf00f940157619cf4d0aff597b0011d699f301f0e5e63131965ece79edc41bf`.
The later locked run requires explicit approval and the SHA-256 of the
completed owner review. The provenance field records how judgments were
produced and reviewed.

## Performance, replay and regression

On the final installed wheel, the 10,000-run lexical workload measured
45.24 ms p95 orchestration overhead against the 50 ms ceiling. Full
retrieval was 54.22 ms p95 and packing was 10.98 ms p95 over 40 requests
after five warmups. Measured incremental private commit was 11.53 MiB.
The 2,048-token case kept 15 citations and omitted five, with 1,742 input
tokens and a 256-token reserve. At 100 tokens with 24 reserved, packing
abstained with `context-budget` while the full packet remained supported.
The 4,269-byte trace replayed across two read-only sessions against the
same source and refused replay after a workspace revision change. Default
tracing emitted nothing. The trace contains no query text or excerpts.

The consolidated run on the initial runtime passed 289 Python and 96
Chromium tests, with no skipped tests reported. One upstream TestClient
deprecation warning remains. A security regression then demonstrated that
source-filtered callers could see a derived workspace aggregate. The
final runtime withholds derived facts when using a source-level permission
filter. All 21 targeted C3, structured and lexical tests passed after that
correction. The full suites were not repeated after the scoped change.

An initial control exceeded the inherited non-regression investigation band.
Same-interpreter ABBA measurements at 10,000 runs gave Registry warm p95
45.04/44.95 ms on the baseline and 42.89/42.51 ms on C3. Lexical was
16.11/7.52 ms baseline and 11.07/12.92 ms C3. Structured was
13.93/7.42 ms baseline and 13.43/15.12 ms C3. Timings varied by block.
An isolated symmetric-export repeat of the experiment filter gave
20.03/23.87 ms baseline and 17.68/21.36 ms C3. The initial increase did
not repeat. The experiment and Explorer handlers are unchanged by C3.
The 15 ms absolute Registry gate remains unmet. Existing lexical and
structured latency ceilings remain in force. The unchanged startup asset
measures 116,986 gzip bytes against 120 KiB.

## Wheel, isolation and retained limitations

The offline rehearsal copied an existing disposable dependency
environment and installed only the local C3 wheel. The matching candidate
served all 12 expected asset hashes and rolled back to `0101612`; both
synthetic datasets and schema 5 survived. Structured answers, literal
keyword search and citation reopening passed. Direct semantic requests
received no route and Stage 9 verification and generation were refused.
No owner evidence was embedded.

The FP32 fixture ran under the existing Windows Job Object. The measured
private-commit bound, including the supervisor increment, was 271.20 MiB.
The synthetic vector sidecar was 224 KiB. It used the retained CPU-only
reference and two encoder threads. This small fixture is not a new
10,000-run semantic benchmark, a cold-model startup qualification or
a qualification of the 100-change update path. C2 measurements and limits
remain the evidence for those workloads. Filesystem isolation, enforceable
native egress and bidirectional Training Studio admission remain
unqualified. Stage 9 remains disabled and the owner dashboard stays at
`0101612`. C1's failed hybrid gate and all 35 issue records remain open
or retained at their prior status. Raw evidence includes
`.cache/c3/fp32-final/development/result.json`,
`.cache/c3/final-measure/results.json`, the suite logs, and
`.cache/c3/final-wheel/rollback-evidence.json`.
