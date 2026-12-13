# C2 pre-edit qualification freeze

Baseline at 04853c3 on the same disposable Windows x64 environment.
Existing 10,000-run TestClient controls, warm p95 in ms: overview 7.39,
Explorer runs 18.36, Registry 13.30, filtered experiments 5.09, structured
3.89, lexical 2.82. Existing release budgets and recorded misses remain.
C1 reference corpus, supplementary judgment and selection locks and
scored results are immutable. Relationship cases are fresh synthetic
fixtures. Development and held-out families have distinct source IDs and
recorded evidence. These controlled cases test the proposed relationship
logic and do not claim newly owner-judged semantic quality.

Freeze the existing ceilings: 768 MiB attributable private commit,
512 MiB total vector storage including staging and journal, one worker,
two encoder threads, 750 ms warm p95, 2 s valid-index cold and 15 s for
100 changed documents. Retain the 120 KiB gzip entry, four Explorer
queries and zero per-row Registry blob reads. Report invalidated, skipped
and unmeasured controls. Measure 10,000 actual seeded authoritative runs,
100 edited records and a separate 100,000 distinct-document scan with
active and staging generations. Measure cold index retrieval once and
warm p95 over 40 queries. Use same metadata filters, revision checks and
citation reopening in integrated measurements. Use synthetic embeddings
for geometry stress and identify model-backed results separately.

Token limit is 128 inclusive. Scope filters and authority precede scoring
or expansion. Exact FP32 input vectors and deterministic ID ties form the
reference. Expansion uses at most five authorized parents, three eligible
neighbors per parent, one hop and a total cap of 20. Report complete
independent evidence sets at 3, 5 and 10, nDCG and irrelevant top-three
results on the fresh fixtures. This is scope qualification, not production
activation. Frozen C1 thresholds are not amended.
