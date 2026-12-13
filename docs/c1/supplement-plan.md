# C1 supplementary qualification proposal

## Freeze and owner relevance review

The companion dataset has 48 queries, 48 synthetic metadata records and 12
relationship edges across 12 source families. It uses a fixed six-family
development and six-family held-out split. Each partition searches only its
own sources. The split is assigned before any execution. The judgments are
provisional. The original corpora, judgments and measured results remain
historical and unchanged.

Review the six held-out families first, four questions per family. Read a
record's title, detail and explicit edges with system names and ranks hidden.
Grade 2 for evidence that directly supports a required claim, 1 for useful
context, and 0 for a plausible distractor. Mark multiple unresolved matching
entities ambiguous and mark unsupported facts insufficient evidence. For
complementary cases, list the independently required evidence roles and the
acceptable records per role. A duplicate from one role cannot complete a set.
Confirm or correct the author-proposed judgments, audit the remaining
development families as needed, and freeze the approved bytes and hash.
If the candidate search pool includes cross-family matches, judge the blind
union of unjudged top-ten hits before scoring. Run this pooling once without
showing held-out ranks or channel identities to the tuning operator. Small
family counts make intervals exploratory, even after review.

The owner can return the Markdown worksheet or a completed copy of the JSON
template. After transcription and review, create a canonical lockfile with
`python scripts/c1/blind_review.py --freeze reviewed.json judgments.lock.json`.
The command validates the corpus digest, all 24 dispositions, grade values,
role references and reviewer identity. It emits the SHA-256 of the normalized
judgments and refuses to overwrite an existing lockfile. The tuning process
must use only the development split. Release the reviewed lockfile only to
the one-time held-out scorer after hashing the selected configuration.

## Retrieval comparison and frozen proposal

Keep production literal-AND BM25 as the baseline. Prototype relaxed BM25
using at most 24 literal tokens, an OR candidate query and at least two
distinct matched tokens for multi-token requests. Use existing field weights
and a stable ID tie-break. Compare both lexical variants with FP32 dense and
the existing INT8 dense candidate using normalized FP32 exact cosine.
Use the same evidence bytes, filters, evaluator and approved judgments.
Resolve explicit identifiers, version constraints and scope before retrieval.
An exact source ID may expand only to verified, eligible links. Limit each
channel to 50 candidates and use RRF k=60. Choose the lexical partner and
lock configurations on development data. No indexed expansion or text edits
to match queries. Score held-out once.

Retain the original +0.03 absolute nDCG@10 improvement over literal-AND
BM25 with no Recall@10 regression, plus existing factual and citation gates.
For hybrid value independently require at least +0.03 absolute nDCG@10 over
the strongest individual channel on the same reviewed retrieval-eligible
held-out queries, no Recall@10 regression against that channel, and at
least a 10 percentage point increase in complete evidence sets at rank 10
over the strongest individual complete-set result. With five complementary
held-out cases, one additional complete set clears the latter threshold.
Report paired topic-family bootstrap intervals and each query's result.
Treat a confidence interval spanning zero as inconclusive for advancement.
Define the held-out strongest individual channel as the maximum macro nDCG@10
among the four frozen individual channels, with ties broken by Recall@10,
then literal BM25, relaxed BM25, FP32 and INT8 in that order. Compare hybrid
Recall@10 against that channel and complete-set coverage against the maximum
individual coverage. Within each paired family bootstrap draw, recompute
the best individual statistic before subtracting it from hybrid. That
comparison is for evaluation only. No channel configuration changes or
reruns are allowed after held-out scoring.
Report exact-ID and abstention correctness separately and require zero
incorrect substitutions or unsupported assertions in those fixtures.

## Matched runtime runs

Use the installed disposable environment and the two existing artifacts.
Measure warm and cold retrieval, tokenization, encoder inference, scan,
fusion and evidence hydration separately. Use a single worker, two compute
threads and a 128-token cap inclusive of special tokens and prefixes. Split
at field boundaries, preserve field identity, and reject unsplittable
oversize inputs. Compare singleton against mixed padding in batches 1/8/16.
Collect private commit across the complete process tree, including launcher,
worker, native runtime, parent, vector buffers and staging, using aggregate
Job Object peaks plus workspace-process measurements. Preserve the 768 MiB
incremental private-commit limit, 512 MiB vector-sidecar limit with staging,
warm p95 750 ms, cold p95 2 s with a valid index, and 100 changed documents
in 15 s. Report initial construction separately. Benchmark FP32 and INT8
against the same randomized order and measured token-length distribution.
INT8 remains a candidate only if it provides a repeatable resource gain
without a retrieval or integrity regression.

The prior 310 ms probe encoded 100 very short, unique synthetic strings as
one warmed process and staged an NPY array. It did not reuse those 100
embeddings. The recorded cache hit was a separate lookup of one seeded record.
The 22.7 embeddings/s figure was batch-8 near the 128-token cap. Comparing
the two as one indexing rate would be invalid. Record tokens and batch
padding, then measure empty-cache construction and warm incremental changes
with matchable lengths. Start with a 1,000-record pilot and one matched
10,000-run-shaped stream of inspected, policy-eligible metadata. Count
documents separately from runs. Test restart with a checkpointed batch
ledger keyed to source revision, model/tokenizer digest and chunk version.
Publish only a fully verified generation and discard invalid staging.

## Embedding-only containment proposal

Pin local model, tokenizer, dependency and contract hashes. Verify artifacts
before load and hold a read-only handle to the verified copy. Deny external
tensor references, custom providers/operators, unapproved graph domains,
and operators outside the fixed reviewed graph allowlist. Use a typed pipe
contract containing text, request ID and token cap. Return only finite
normalized 384-dimensional vectors tied to the request ID. Reject paths,
URLs, plugins and commands. Give a separate worker identity access only to
approved binaries and private scratch. The broker owns workspace reads,
revalidates authorization and writes the sidecar. The worker has no
workspace or credential access.

Create the worker suspended, assign it to a non-breakaway Job Object with
kill-on-close and aggregate memory/process limits, then resume. Hold the
controlling handle only in the supervisor. On deadline or cancellation,
terminate the job and confirm zero active processes before releasing shared
admission. Test assignment failure, descendant cleanup and parent crash.
Recover only validated staging for the current source revision. Fail closed
if containment or cleanup cannot be confirmed. Training Studio retains
priority, and search continues through its existing modes when embedding
is paused or unavailable.

Job Objects and filesystem ACLs enforce their respective resource and
access boundaries. Thread settings, local-only loader code and Python
socket stubs are cooperative measures. Require an independently qualified
native egress boundary for the embedding identity and descendants, including
brokered resolution, before production selection. Consider a capability-
restricted token only if this boundary can be demonstrated, or a separately
approved networkless guest. Neither is currently qualified on the owner host.
No firewall or adapter changes, disconnection trials or Stage 9 research
are part of this proposal.
