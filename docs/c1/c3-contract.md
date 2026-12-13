# C3 internal contracts

C3 adds Python interfaces only. The existing Intelligence HTTP handlers
retain their shapes and lexical search behavior. The dashboard does not
import C3. Schema 5 remains the authoritative store.

| Interface | Responsibility |
| --- | --- |
| `retrieval.Request` and `retrieve` | Typed intent lanes, explicit mode, scope, optional exact entity and roles. Auto chooses the lexical discovery lane. Compound requests retain independent ordered outcomes. |
| `retrieval.Packet` v1 | Claim decisions and cited authoritative text, ranked support, exact workspace and revision identity, authorized alternatives, verified relationship receipts, distinct role assignments, reasons and scientific restrictions. |
| `retrieval_sources.workspace_retrieval` | Same-workspace authority with a SQLite revision watch, request-local reopen cache and busy/timeout outcomes. Structured answers reuse existing validators. There is no production semantic backend. |
| `context_packet.pack_context` | Whole source fields with exact spans, deterministic ordering, source-local deduplication, optional parent diversity and a caller-supplied rendered token counter. Mandatory claims, source roles and relationship provenance are allocated first. |
| `retrieval_trace.capture`, `export`, `replay` | Opt-in bounded JSON trace and exclusive export. Verify build, config, request digest, workspace and revision before replay, then compare the authorized packet and ranks. |

A request supplies `fact`, `discovery` or both. The fact lane delegates to
the existing deterministic pattern vocabulary and scientific checks.
Source-level access filters withhold aggregate and other derived
citations whose constituent permissions cannot be established.
Explicit run or model identities constrain the corresponding evidence.
Dataset and experiment identities apply their exact scope. Discovery
uses scoped literal BM25 and preserves channel ordering. No-match,
unavailable, busy, stale, timeout, ambiguous and incompatible outcomes
are distinct. Findings from the fact lane can remain supported when a
discovery lane fails. An unsupported fact is never answered from discovery
text. When the authority revision changes, discard the whole packet.

Citations from structured answers, discovery and expansion are reopened
against the current authority. Only verified edges with authorized
provenance enter the packet. The workspace adapter provides dataset and
experiment membership edges for navigation. Scientific edges require a
separate verifier. Source-based role assignment rejects two citations
to the same source for independent roles.

Packing counts the complete rendered instructions, metadata and quoted
untrusted spans. It separately reserves output and omits optional spans
before mandatory spans. If mandatory material does not fit, the packed
result abstains with `context-budget` and retains the full packet decision.
Packing does not generate or execute text. A future model integration
must provide its own correct tokenizer and template.

A trace contains fingerprints, source and revision identities, ranks,
decision and role receipts, and optional bounded numeric timings and
packing counters. It excludes raw queries and excerpts. Default workspace
revisions are session-bound. Durable replay is opt-in for rollback-journal
databases up to 64 MiB and uses a watched digest of the metadata database.
Cross-session replay validates the exact stored digest and fails closed
on any modification. Traces are local derived data and may disclose
which sources were accessed.

See the [qualification freeze](c3-freeze.md) and [blind worksheet](c3-owner-review.md).
Production semantics remain gated on filesystem containment, enforceable
native egress and shared Training Studio admission. Qualification uses
the existing BGE FP32 artifact against fixed synthetic evidence only.

## Scientific explanation claims

The internal fact lane accepts exact run selectors for comparison,
validation protocol equivalence, pooling and fixed-weight permutation
questions. A scientific claim carries a category, reason code and one
revision-bound citation. A supported negative explanation and an
abstaining refusal can coexist in the same packet. A valid observation
can also survive an unavailable discovery lane. Unqualified evidence
leaves the packet abstaining.

Verified split membership distinguishes different validation populations
from reordering the same rows. Different dataset bytes alone do not
identify distinct populations. A pooled metric would require an
authoritative pooled evaluation. C3 does not compute a combined score.

Optional `scientific-evidence.v1.json` records may declare
`validation_method` as `chronological` or `randomized` and may record
a `permutation` with the feature identity and `weights_fixed`.
The record is bound to the run, dataset version and verified split
artifact digest. The permutation feature must be present in the
validated manifest. These are recorded method declarations. They do
not independently reconstruct sample timestamps or a retraining result.
Missing or inconsistent declarations cannot support a method claim.

The C3 adapter reopens scientific citations before returning claims.
Source-filtered sessions withhold derived scientific records. The
structured and lexical HTTP schemas are unchanged. Scientific citations
are resolved by the internal authority.
