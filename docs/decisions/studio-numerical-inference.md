# Objective 4 · Studio numerical inference

Train a new Ridge or decision tree in Studio. Open Playground from evaluation,
a specific validation row, the run or its Registry entry. Predict using finite
manual inputs or a sample. Editing removes the old computed result and hides
the recorded comparison until the inputs match. Predictions are transient.
Ranges describe training observations, not prediction validity guarantees.

The trusted training worker extracts numeric state before serialization.
The parent reconciles validation predictions before atomic publication of
studio-inference.v1.json alongside the fitted pipeline and evaluation.
The reader verifies stored bytes, run identity, dataset, evaluation, fitted
artifact, ordered features and preprocessing. It checks structure and repeats
validation parity before inference. It never deserializes model.pkl. This
trusts the local training worker and workspace metadata. Hashes do not
authenticate a database replaced together with all its artifacts.

- Ridge uses fitted means, positive scales, weights and intercept. Compare
  finite outputs with math.isclose using absolute and relative 1e-12.
- Studio trees validate all reachable nodes, depth, indices and probability
  vectors. Compare binary32 inputs against binary64 thresholds, left on
  equality. First maximum wins in exact recorded string class order.
  Require exact class and probability absolute error at most 1e-12.
- Recorded profile for the new adapters is Windows, Python 3.12.10,
  scikit-learn 1.9.1 and NumPy 2.5.5. Original Wine rules remain separate.
  Prior runs have no retroactive export. The 8192-byte request cap still
  applies, so especially long headers can prevent interactive use.
- Logistic and SGD could reuse the container and binding. Logistic has
  [documented reduction counterexamples](007-numerical-inference-evidence.md).
  SGD needs separate binary and multiclass score, normalization and tie
  qualification. Neither is enabled. No tree path explanation is added.

## 2026-12-22 · Installed checkpoint

Source 75fa0b2477236f985c16f647a3d10feac8deece2. Offline wheel SHA-256
a001a71c32c456cb489a568bf2aa53d27b45cd6e33ee3ef2fa3f87a24ff39ab2.
Ignored .cache/obj4 contains red.txt, all.txt (110 passed, three missing
archive skips), final.txt (36 overlapping focused passes), build.txt
(117.06 kB entry gzip, soft target 120), installed.txt and general-ml-evidence.
Diabetes 88 rows max absolute difference 2.842171e-14, bundled Wine alcohol
35 and synthetic linear 8 exact. Iris 30 and binary 8 matched all labels
and probabilities exactly. browser.txt and dark.txt cover editing, keyboard
selection, Registry, responsive widths and exact row navigation. activation.txt
records matched backup and rollback rehearsal. Restore the prior 6d7cf75
pin via managed stop and verified backup and rehearsal if needed. Preserve
newer data. Await owner review.

Self-review 7.60 to 8.75/10, all weighted categories sampled. Functional
8→9 and science 8→9 after installed sample and parity checks. Security 8→9
after corruption and stale identity controls. Reliability 7→9 after managed
rehearsals. Testing 7→9 after negative and browser tests. Architecture 8→8
because the reader repeats CSV parsing. Performance 7→8 based on bounded
work and bundle size, without peak-load timings. Compatibility 8→8 due
to missing historical fixtures. UX 7→8 after correcting Studio row numbering
and adding retraining guidance, pending human review. Documentation 6→9
after recording contracts, limits and evidence. No independent review claimed.
