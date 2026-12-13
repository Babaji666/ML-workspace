# C4 pre-edit verification freeze

Baseline source is 740570e. On the existing 10,000-run synthetic control,
warm p95 in ms was 8.35 overview, 18.51 Explorer, 17.12 Registry, 8.35
filtered experiments, 5.64 structured and 4.96 lexical. C3 internal
orchestration p95 was 17.88 ms, with 22.33 ms full retrieval and 6.17 ms
packing. The raw pre-edit observations are in .cache/c4. The Registry 15 ms
absolute target remains open.

Freeze 50 ms p95 orchestration on the matched 40-request control after five
warmups, existing structured and lexical targets, four Explorer queries,
zero Registry per-row blob reads and 120 KiB gzip startup. Measure the
same science requests on fresh disposable evidence before and after the HTTP
adapter, timing the factual service, retrieval/reopening and full HTTP
separately. Report process memory with scope and run shape. Preserve frozen
C1–C3 evaluation data. Controlled cases qualify implementation only.
Retain all prior resource caps and product activation gates.
