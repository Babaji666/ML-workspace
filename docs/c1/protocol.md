# Package C1 frozen protocol

Synthetic experiment titles and detail fields only. Twenty topic families, 200
queries, balanced 100 per partition, and disjoint source families. Eight
assistant-authored synthetic semantic formulations per family, one exact identifier case,
and one abstention case. Relevance 2 marks the primary record and 1 marks the
follow-up. Negatives and controls remain in each partition. Judge strictly
within each partition. No edits after observing ranking. The exact-metadata
suite remains separate. The semantic prompts were authored against fixed source
titles and descriptions and those fields are identical across retrieval modes.

BM25 uses existing literal AND tokenization, FTS5 and title/body weights 4/1.
Dense uses BGE CLS and normalized FP32 exact cosine. Hybrid uses unweighted
RRF k=60 and independent top 50 lists. Sort ties by source ID. Explicit IDs
route exactly. Unsupported operations and underspecified rankings abstain.
Report raw semantic results separately from the mixed routed score. Metrics
use binary positives for Recall, MRR and Precision@10 and graded gain
2^grade-1 with log2 discount for nDCG. Bootstrap paired topic-family means
with 2,000 draws and seed 8451. Relevance judgments were author-proposed
and did not receive independent human review. Holdout is evaluated once on the frozen
configuration. Gate on +0.03 absolute semantic nDCG@10 and no Recall@10 regression.

Target Windows AMD64. One CPU session, sequential execution, two intra-op
threads, one embedding worker, no spinning. 768 MiB incremental private
commit and 512 MiB vector-sidecar budget including staging. Primary 10,000-run
shape, hybrid warm p95 750 ms, cold p95 2 s with valid index, 100 changed
documents in 15 s. Report cold build separately. Profile batches 1/8/16
at 128/256 token caps. Use 128 tokens and the BGE query prefix as the
preselected release-prototype baseline. Preset model parity tolerance
max cosine error 0.00001 and max absolute normalized component error 0.0001.
Retain the prior Stage 10 and Stage 9 gates. No production activation.
