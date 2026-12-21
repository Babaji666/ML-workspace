# Stage 10D private scoring worksheet

Copy this blank worksheet to reviewer-controlled storage. Keep case text,
source details and ground truth private until evaluated under the freeze.
Use stable opaque IDs for the summary you return. This worksheet records
measurements under [C3 freeze](c3-freeze.md) and
[the Stage 10D handoff](stage10d-qualification.md). It introduces no new pass
thresholds.

## Freeze receipt before scoring

| Item | Reviewer entry |
| --- | --- |
| Reviewer name, affiliation, independence and date | |
| Source family disjointness check and exclusions | |
| Case count by stratum and eligibility counts | |
| Corpus, judgments, source projections and role set SHA-256 | |
| Source revision, wheel and helper digests | |
| Workspace file manifest, configuration, environment and tool versions | |
| Matched ranking arms and exact context counter, instructions, allowance and reserve | |
| Freeze timestamp and owner approval reference | |

## Private case and claim worksheet

Record one case row per attempted or excluded case. Record one claim row
per expected claim, expected refusal, or independently identified forbidden
assertion. A case can need a supported explanation and a refusal at the
same time.

| Case ID | Stratum | Requested and attempted lanes | Status | Packet hash | Capture error or exclusion reason |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

| Case ID / claim ID | Required claim or forbidden assertion | Frozen evidence IDs and required spans | Observed claim and citations | Pass / fail / unmeasured / N/A | Reason |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

| Case ID / arm | Expected and observed clarification or abstention | Citation unique / unauthorized / stale / dangling | Recall @3 / @10 | nDCG @3 / @10 | Complete roles @3 / @5 / @10 | Packed complete roles |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

| Case ID / arm | Input budget and output reserve | Rendered count and overflow | Required spans retained / required | Irrelevant share | Redundant share | Evidence-fit notes |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

## Counting and decision

- Record missing required explanations and unsupported or forbidden
  assertions separately. Credit an explicit refusal only when it matches
  the frozen expectation and the packet does not assert the forbidden claim.
  Score each part of a mixed answer. Do not use the single-factual-lane
  shortcut for mixed cases.
- Use `ranking_scores` for judged channel ranks. Keep unique source IDs,
  graded relevance and the predeclared ranked denominator. Cases without
  discovery intent or positive judgments can be inapplicable under the
  protocol. A requested but unavailable ranked lane is unmeasured. Score
  complete independent sets from the resulting support order, preserving
  distinct evidence roles and source independence. Keep governing authority
  and ambiguity evidence separate from ranked discovery.
- Score context packing separately with the pinned counter and identical
  allowances across approved arms, including the frozen 2,048-token and
  tighter cases. Record actual rendered size, required-span retention and
  whether all mandatory evidence fits. No token overrun or loss of a
  supported complete set when all required evidence fits.
- Require **100% expected clarification/abstention, 100% valid citations,
  and zero unauthorized disclosures**. Report forbidden assertions as
  failures. Do not treat capture success as explanation success. Mark
  gated semantic and generation arms unmeasured where required.
- For each aggregate, return pass / eligible, fail / eligible, and
  unmeasured and inapplicable counts with reasons. Include all attempted
  cases and declare the unit used per row (case, claim, citation or set).
  Never drop failed requests, change the denominator or retune held-out
  cases to get a pass.

## Return to owner after scoring

Provide the signed receipt and aggregate worksheet by stratum and mode,
opaque case IDs for adverse and excluded outcomes, all deviations and the
decision per frozen gate. Attach a manifest of private evidence hashes and
retention or access instructions. Preserve the historical 0/3 explanation
and 1/4 lexical complete-set results separately. The owner can share the
summary for assessment while the reviewer retains protected details.
