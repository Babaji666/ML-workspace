# C3 scientific explanation correction — 2026-12-13

**Recommendation** Close the scoped implementation correction for owner
review. Keep independent claim-level explanation qualification and
production activation open. The historical locked C3 results stand.

## Root cause

The held-out fixture adapter returned a generic incompatibility message
for the two comparison cases and no authoritative explanation for the
retraining question. That result alone does not establish a production
defect. Inspection identified separate production limitations. The
comparison validator already checks dataset identity and recorded
partitions, but its public report intentionally gives short compatibility
reasons. The C3 adapter forwarded that answer as a single claim, so a
supported negative explanation could not coexist with a refused conclusion.
The split contract records row positions and ordering. It cannot establish
how chronological or randomized selection was performed. A permutation
refusal similarly requires a bound method record, not method wording in a
run name or query.

## Implemented behavior

`6903504` reuses the comparison validator's verified inputs to distinguish
different validation membership from reordered identical rows. It adds
bounded, revision-bound optional method evidence for recorded chronology,
randomized validation and fixed-weight permutation. The internal adapter
emits separate observation, negative-explanation and refusal claims with
reason codes. The authority reopens the citation before return and rejects
changed evidence. Source-filtered sessions withhold derived scientific
citations. The comparison and structured HTTP responses retain their
existing format. Context ranking and packing policy are unchanged.

The method artifact records declared procedure and identifies its run,
dataset version and split digest. The correction verifies that binding and
the supported manifest feature for permutation. It does not audit source
timestamps, rerun a recorded protocol or infer an unpublished retraining
result.

## Actual installed-wheel examples

The following supported statements were emitted from fresh disposable
records. Each had a reopened citation and a separate refused conclusion.

| Case | Supported explanation | Refused conclusion |
| --- | --- | --- |
| Different observed validation populations | “The verified splits identify different validation rows in the same dataset. These evaluation populations do not justify a single combined score.” | A pooled score without an authoritative pooled evaluation |
| Different declared validation methods | “One record declares chronological validation and the other randomized validation. The recorded protocols are different.” | Equivalence of those protocols |
| Fixed-weight permutation | “The recorded permutation varies an input at inference with fixed weights. It does not establish the outcome of retraining after feature removal.” | A retraining result without a separate evaluated refit |

## Verification and retained evidence

Five initial explanation tests failed before production edits. The final
focused regression passed **43 tests**, including eight new science cases.
The cases covered actual citation reopening and revision drift,
authorization, incomplete evidence, order-only split differences, valid
same-method comparison, and partial support when discovery returned no
match. The suite emitted one inherited TestClient warning.

Disposable wheel `6903504` verified its build identity, 12 served asset
hashes, legacy structured and lexical routes, and the three explanations
above. It was installed offline into a temporary package target using the
existing dependency environment. The wheel SHA-256 is
`a203d167aef1741925ce574babbf50267b4ad96b500e0608a8d6109e98726bc5`.
The matched 10,000-run control measured **39.03 ms p95** orchestration
overhead against the 50 ms ceiling, 47.44 ms p95 full warm retrieval and
12.04 MiB incremental private commit. The new science examples individually
took 29.00, 50.34 and 76.33 ms end to end, including artifact reads and
validation. These are individual samples. Scientific-path p95 was not
measured.

The locked held-out receipt count remains one and the result SHA-256
remains `65bacb34d091ff3f89ea0eebc7850584bc06cbce43b5baa78c7c837586302d60`.
The historical **0/3 required explanations** and the lexical **1/4
complementary evidence sets at rank 5** remain recorded. The held-out
**42.19% irrelevant FP32 excerpt-token share** is the mean over 20 packets
with excerpts per FP32 mode. The separate 35.16% FP32 development finding,
failed C1 hybrid gate and 15 ms Registry target remain in place. Context
relevance is a future task.

All 35 issue records remain. Port 8010 still serves verified `0101612`
on schema 5. Production semantic execution and Stage 9 generation stay
disabled. Filesystem containment, native egress and bidirectional shared
admission remain prerequisites. No owner dashboard refresh or held-out
rerun was performed.

Local evidence is in `.cache/c3/science/focused.log` and
`.cache/c3/science/installed-results.json`.
