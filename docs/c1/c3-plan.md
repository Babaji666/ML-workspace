# C3 retrieval orchestration and evidence context

**Status** Implementation approved and completed for internal review.
Development qualification is recorded. Held-out scoring awaits owner review.
[C3 results](c3-results.md) · 2026-12-13

Deliver one read-only Python package for routing a request, resolving
entities and assembling citation-bearing evidence. Exercise semantic
retrieval through deterministic backends and the existing disposable
FP32 setup. Keep the owner-facing structured and lexical interfaces
independent. C3 requires no dashboard change, schema migration or new
production runtime.

## Routing and authority

1. Use a typed request with `auto`, `structured`, `lexical` and
   `semantic` modes. In auto, route supported factual intents to the
   existing structured service and other discovery requests to lexical
   search. Allow explicit semantic discovery only in qualification.
   Compound requests can combine a structured result with one discovery
   channel. Keep the sections separate and preserve channel ranks.
   RRF remains outside scope after C1 failed its added-value gate.
2. Resolve exact identifiers and eligible names before discovery. Apply
   workspace authorization and dataset version, experiment, kind and
   status constraints to the request, each channel, expansion and final
   citation opening. Preserve duplicate-name ambiguity and ask for
   clarification when one entity must be selected. Exact constraints
   survive every route. A missing exact ID cannot become a fuzzy match.
3. Reuse `intelligence.answer`, `analysis` and `reopen` for exact facts,
   scientific checks and citations. Use `evidence_search.Index` for
   literal BM25 and C2's `VectorIndex` and `EvidenceSource` for the
   disposable semantic channel. Bound each selected channel to 20
   candidates, with a shared deadline. Reuse `expand` and
   `complete_roles` for a verified one-hop expansion. The existing
   five-root, three-neighbor and 20-candidate expansion caps still apply.
   Membership provides navigation. Scientific relationships require an
   authoritative validator. Fail closed on authorization, citation or
   revision failure.
4. Return an explicit channel outcome for success, no matches,
   unavailable, busy, stale or timed out. An explicit semantic request
   receives its actual outcome. An auto discovery fallback may use
   lexical search when permitted and reports the selected channel.
   Retrieval failure never changes a factual request to a discovery
   answer. Conflicting eligible records remain visible with their
   provenance and scientific scope.

## Evidence packet and context selection

| Typed field | Contract |
| --- | --- |
| `request` | Intent, requested and executed mode, exact resolved entity keys, unresolved choices and effective scope |
| `facts` | Typed authoritative values or computations with metric, population and split where applicable, and citation references for each assertion |
| `support` | Ranked evidence references and selected fields with workspace, kind, stable source ID, revision, optional artifact digest and reopened citation |
| `relationships` | Directional source and target references, edge meaning, validator identity and a provenance reference |
| `requirements` | Required, satisfied and missing evidence roles, distinct sources for independent roles, conflicts and comparison restrictions |
| `decision` | `supported`, `clarify` or `abstain`, with reason codes and claim-level support for mixed requests |
| `ordering` | Authority first, then missing-role coverage, channel rank and stable identity ties. Preserve separate citations for corroborating sources |

Use a versioned model-independent packet. Bind all facts and supporting
records to reopened revisions in the authorized workspace. Keep bare search
hits out of factual conclusions. Select excerpts by field and source span.
Retain units, qualifiers, comparison restrictions and citation markers.
Deduplicate repeated spans within a source and prefer diverse parents for
optional support. Allow a required role to use a different field from a
shared source only when it does not require independent corroboration.
Treat excerpts as untrusted data throughout. A later tokenizer adapter
owns a separate packer, counts the rendered template and reserves output.
Use 2,048 tokens as a proposed synthetic test case, alongside tighter
allowances. The caller supplies the actual model allowance. Discard
optional excerpts first. If mandatory evidence and citations cannot fit,
return a context-budget abstention for the packed result while retaining
the full packet's sufficiency decision.

## Test-first delivery and qualification

Freeze a matched run of the existing 10,000-run controls before code
changes. Write failing tests for exact ID collision, ambiguity, metadata
precedence, scoped expansion, stale/deleted/unauthorized citations,
timeouts and unavailable channels. Add tests for scientific restrictions,
injection-shaped text, independent roles, stable packing and trace replay.
Implement routing and evidence assembly together, then run one consolidated
qualification plus a disposable installed-wheel check.

Propose 48 fresh synthetic questions in six families covering exact IDs
and metadata, paraphrases, complementary roles, stale or missing sources,
duplicate names and conflicting results, and scientific incompatibility.
Split into 24 development and 24 held-out questions by disjoint source
families, with all six task categories represented in each partition.
Use a reviewable worksheet with
retrieval grades, role sets, answer sufficiency and expected decisions
reviewed separately. Keep rankings hidden during judgment review, state
judgment provenance and freeze hashes before held-out scoring. Keep C1 and
C2 results intact. Compare routing and assembly with the same qualified
single-channel baselines. Within each result set, compare uncompressed
field selection with the compact packet under the same token allowance.
Report Recall and nDCG at 3 and 10, complete
sets at 3/5/10, irrelevant context token share, redundant tokens,
per-question misses and family-level variation. Require identical exact
results and no loss of supported complete sets for the locked cases when
their required evidence fits. Require 100% valid citations and expected
clarification and abstention decisions on controlled cases, zero
unauthorized disclosures and zero budget overruns. Keep the original
relevance thresholds and require fresh evidence of benefit before any
changed ranking policy is promoted.

Measure per-phase p95, peak attributable private commit, storage and
revalidation work. Use bounded top-K, request-local reopen memoization
for unique citations and field selection before packing. Freeze the
proposed 50 ms p95 orchestration-only overhead budget on the matched
disposable host before edits. Preserve the 750 ms warm and 2 s valid-index
cold p95 targets, the 15 s primary 100-change gate, 768 MiB incremental
commit, 512 MiB storage, one worker and two compute threads. Preserve
structured and lexical latency budgets, the four Explorer queries, zero
Registry listing blob reads, the 15 ms Registry target and the 120 KiB
frontend budget.

Make tracing explicit and off by default. Use a bounded versioned local
export with build, configuration and fixture digests, scope and revision
identity, ordered citation IDs, channel decisions, ranks, role coverage,
packing counts and per-phase timings. Omit query and excerpt text by
default. A replay takes the original request separately and requires
matching versions and revisions. Record an explicit stale or non-replayable
outcome on mismatch. Traces are derived files, with no schema 5 changes.

## Containment decision

Continue independently safe C3 work with production semantic execution
disabled. The current Windows Job Object controls the process tree and
resources. The observed filesystem escape, unqualified native egress and
unqualified bidirectional Studio admission still block activation.

A separately provisioned guest with no virtual NIC, no workspace mounts and
a single narrow, authenticated host-to-guest embedding transport is the
credible enforceable option to assess later. Hyper-V sockets provide a
non-IP transport. Disable other host integrations and ensure the broker
offers no filesystem, network, resolver or execution proxy. A network-disabled
Windows Sandbox is useful for a disposable batch experiment, but its documented
network and folder controls do not qualify a reusable broker or durable
admission. No suitable guest, host integration or complete resource budget
has been qualified here. [Hyper-V sockets](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/make-integration-service)
· [Windows Sandbox configuration](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file)

If separately approved, limit feasibility to one synthetic proof on an
already provisioned host. Verify pinned artifacts and operations, least-
privilege access, native and brokered IPv4/IPv6/DNS denial for descendants,
bounded IPC and scratch, total guest and host overhead, and reciprocal
admission with cancellation, crash cleanup and release only after confirmed
exit. Stop if a prerequisite or ceiling cannot be met. C3 needs no policy
changes or owner data. Stage 9 and production semantic routes remain gated.
Generated answers, tools, new models, INT8 deployment, ANN, cross-encoders
and Stage 11 remain deferred.
