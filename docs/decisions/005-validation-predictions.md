# Record validation predictions as immutable artifacts

Status: implemented on the Stage 7 development branch.

The two supported Wine producers already fit on the recorded training indices and score a
fixed validation partition. Save their per-row results from the same arrays used for accuracy
and macro-F1. The 36 held-out rows remain reserved for a final test. Reproduction continues to
measure agreement of the saved aggregate scores within its existing tolerance.

## Contract v1

The existing artifact API stores `validation-predictions.v1.json` as a content-addressed run
artifact. The strict record includes `schema_version: 1`, run and dataset version IDs,
dataset SHA-256, digests of the exact `model.pkl`, `manifest.json`, and `split.json` files,
partition `validation`, zero-based indexing, target, ordered integer class labels, row count
and ordered rows. Each row holds the snapshot row index, observed class, predicted class,
and optional probabilities in the artifact's class order. Probabilities must be present
on every row or absent from every row.

The validator binds the record to the saved manifest and split and the run's recorded artifact
digests. It checks the snapshot bytes and target values, exact validation positions in order,
declared class membership, and finite probabilities in [0, 1] summing to one within 1e-9.
Recomputed accuracy and macro-F1 must match both recorded metrics within 1e-12 absolute error.
For macro-F1, a declared class with zero denominator contributes zero. The reader uses the
existing 1 MiB limit for structured evidence. An evidence citation consists of the run ID,
the prediction artifact SHA-256 and the zero-based snapshot row index.

The producers validate the artifact after logging the metrics and the bound files, then
upload it before successfully finishing the tracked run. A required upload that raises
marks that attempt failed through the existing lifecycle. Readers require a completed run.
This validates consistency with recorded evidence, without executing the model or certifying
the producer's claims.

## Compatibility

A new standalone file preserves the strict historical manifest and split shapes, API
routes and schema 5. Older completed runs retain their original files and can report missing
prediction evidence. Each newly supported source digest is explicit where historical
sources are allowed. The installed rerun implementation continues to recognize its own
source digest and adds the exact archived rc6 rerun digest. Unknown sources remain ineligible.

The installed rc6 viewer can still read the schema-5 records. Its rerun allowlist predates
Stage 7 source bytes, so use the newer implementation to rerun runs produced in Stage 7.
The released rc6 quick start keeps using the matching rc6 source distribution.

## Stage 7.2 read path

The two explorer reads verify the exact bytes they parse on each request. Only the dataset snapshot, prediction JSON, manifest and saved split are opened. The model digest binds the evidence to the recorded model metadata. The explorer never deserializes a model. Requests cap each structured record at 1 MiB, the snapshot at 8 MiB and the matrix at 64 classes. Reading at most the registered size plus one byte detects unexpected growth. Each detail checks validation membership before extracting snapshot features.

On-demand verification adds a linear scan per page or row inspection and avoids a mutable derived index or a cache that could serve stale evidence after local filesystem damage. The filtered page contains at most 100 rows. The square matrix uses space proportional to the number of classes squared. Existing list and catalog queries continue to read metadata only. These bounds cover the supported Wine recipes. Schema 5, the rc6 training and rerun source checks, and completed historical records retain their contracts.
