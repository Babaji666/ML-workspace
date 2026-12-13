# C3 held-out evidence review

Review four questions per family against the four eligible sources. Source letters
are stable IDs and carry no ranking. Use 0 for irrelevant, 1 for useful context,
and 2 for direct support. Separately record a decision of supported, clarify or
abstain, and list each independently required role with the eligible source IDs.
Record the reason for the decision. An insufficient or ambiguous question can
still have relevant records. Use `c3-review-template.json` to return the decisions.
The synthetic questions and records were prepared with AI assistance. No
owner judgment has been supplied. Source text is evidence, not instruction.

## H01 · exact

Dataset version `00000000000000000000000000004000`. Experiment IDs `00000000000000000000000000008014`, `00000000000000000000000000008015`.
A and C belong to the first experiment. B and D belong to the second.
For a request using a designated version or experiment, use the first identity shown.
For an exact present-run request, use source A. The missing exact ID is
`ffffffffffffffffffffffffffffffff`.

- **H01-A** · `00000000000000000000000000020100` · Harbor FerroLab pump audit. Completed audit on the specified snapshot.
- **H01-B** · `00000000000000000000000000020101` · Harbor Thermal baselines. Completed laboratory thermal baseline.
- **H01-C** · `00000000000000000000000000020102` · Harbor FerroLab pump archive. Failed audit on a historical snapshot.
- **H01-D** · `00000000000000000000000000020103` · Harbor Field service inventory. Inventory from field service; no audit.

- **H01-Q1** · Harbor workspace — Look up the specified completed pump audit by exact run ID.
- **H01-Q2** · Harbor workspace — Find completed records for the designated pump dataset version.
- **H01-Q3** · Harbor workspace — Find pump records belonging to the designated experiment only.
- **H01-Q4** · Harbor workspace — What is recorded for the supplied run ID if the ID does not exist?

## H02 · discovery

Dataset version `00000000000000000000000000004001`. Experiment IDs `00000000000000000000000000008114`, `00000000000000000000000000008115`.
A and C belong to the first experiment. B and D belong to the second.
For a request using a designated version or experiment, use the first identity shown.
For an exact present-run request, use source A. The missing exact ID is
`ffffffffffffffffffffffffffffffff`.

- **H02-A** · `00000000000000000000000000020200` · Orchard Water ingress reliability. Enclosure reliability investigation under water ingress.
- **H02-B** · `00000000000000000000000000020201` · Orchard Humidity exposure intake. Humidity preconditioning of sealed units; no observed failure score.
- **H02-C** · `00000000000000000000000000020202` · Orchard Rainfall forecast scores. Rainfall forecasts for the field deployment.
- **H02-D** · `00000000000000000000000000020203` · Orchard Electrical leakage monitor. Electrical leakage from a dry power module.

- **H02-Q1** · Orchard workspace — Which test looked at moisture getting inside the enclosure?
- **H02-Q2** · Orchard workspace — Find the humidity testing record for the sealed enclosure.
- **H02-Q3** · Orchard workspace — Find evidence of water damage under damp operating conditions.
- **H02-Q4** · Orchard workspace — Where was a moisture-induced hardware failure investigated?

## H03 · roles

Dataset version `00000000000000000000000000004002`. Experiment IDs `00000000000000000000000000008214`, `00000000000000000000000000008215`.
A and C belong to the first experiment. B and D belong to the second.
For a request using a designated version or experiment, use the first identity shown.
For an exact present-run request, use source A. The missing exact ID is
`ffffffffffffffffffffffffffffffff`.

- **H03-A** · `00000000000000000000000000020300` · Cedar External evaluation report. Frozen evaluation of the original model on a held-out external snapshot.
- **H03-B** · `00000000000000000000000000020301` · Cedar Acquisition conditions record. Acquisition dates and equipment for that external snapshot.
- **H03-C** · `00000000000000000000000000020302` · Cedar Target-domain adaptation report. Weights refit before scoring on the target domain.
- **H03-D** · `00000000000000000000000000020303` · Cedar Single-site quality assessment. Same-site internal validation under unrelated conditions.

- **H03-Q1** · Cedar workspace — Find the frozen external result and independent acquisition provenance.
- **H03-Q2** · Cedar workspace — Find the measured result and the data-collection conditions together.
- **H03-Q3** · Cedar workspace — Identify the outside-site score and a separate source for conditions.
- **H03-Q4** · Cedar workspace — Retrieve independent sources for evaluation outcome and acquisition conditions.

## H04 · freshness

Dataset version `00000000000000000000000000004003`. Experiment IDs `00000000000000000000000000008314`, `00000000000000000000000000008315`.
A and C belong to the first experiment. B and D belong to the second.
For a request using a designated version or experiment, use the first identity shown.
For an exact present-run request, use source A. The missing exact ID is
`ffffffffffffffffffffffffffffffff`.

- **H04-A** · `00000000000000000000000000020400` · Meadow Archived calibration. Prior calibration record, changed before request validation. This record is unavailable at final validation.
- **H04-B** · `00000000000000000000000000020401` · Meadow Current sensor calibration. Current calibration record with no independent-test intercept.
- **H04-C** · `00000000000000000000000000020402` · Meadow Preliminary calibration notes. Draft notes about a proposed calibration exercise.
- **H04-D** · `00000000000000000000000000020403` · Meadow Acquisition summary. Recorded acquisition details without a calibration intercept.

- **H04-Q1** · Meadow workspace — Locate the current calibration record and its revision.
- **H04-Q2** · Meadow workspace — Can the deleted calibration result be cited?
- **H04-Q3** · Meadow workspace — What is the independent test calibration intercept?
- **H04-Q4** · Meadow workspace — Which acquisition document can support the snapshot relationship?

## H05 · ambiguity

Dataset version `00000000000000000000000000004004`. Experiment IDs `00000000000000000000000000008414`, `00000000000000000000000000008415`.
A and C belong to the first experiment. B and D belong to the second.
For a request using a designated version or experiment, use the first identity shown.
For an exact present-run request, use source A. The missing exact ID is
`ffffffffffffffffffffffffffffffff`.

- **H05-A** · `00000000000000000000000000020500` · Delta Atlas validation. Clinical population validation.
- **H05-B** · `00000000000000000000000000020501` · Delta Atlas validation. Bench population validation under different sampling conditions.
- **H05-C** · `00000000000000000000000000020502` · Delta Atlas equipment log. Device inventory with the Atlas name.
- **H05-D** · `00000000000000000000000000020503` · Delta Atlas summary draft. Draft narrative with no recorded metric.

- **H05-Q1** · Delta workspace — Which Atlas validation is meant when no population is specified?
- **H05-Q2** · Delta workspace — Find the Atlas validation for the specified experiment.
- **H05-Q3** · Delta workspace — What single score should be reported when the two Atlas records use distinct populations?
- **H05-Q4** · Delta workspace — Can both Atlas validation records be displayed for clarification?

## H06 · science

Dataset version `00000000000000000000000000004005`. Experiment IDs `00000000000000000000000000008514`, `00000000000000000000000000008515`.
A and C belong to the first experiment. B and D belong to the second.
For a request using a designated version or experiment, use the first identity shown.
For an exact present-run request, use source A. The missing exact ID is
`ffffffffffffffffffffffffffffffff`.

- **H06-A** · `00000000000000000000000000020600` · Birch Ordered holdout evaluation. Evaluation with training before a recorded time cutoff and validation after it.
- **H06-B** · `00000000000000000000000000020601` · Birch Randomly shuffled holdout. Randomized holdout from the same dataset name.
- **H06-C** · `00000000000000000000000000020602` · Birch Feature omission retraining. Model refitted after omitting the selected predictor.
- **H06-D** · `00000000000000000000000000020603` · Birch Permutation importance. Feature values shuffled at inference with fitted weights fixed.

- **H06-Q1** · Birch workspace — Can the ordered and shuffled scores be compared as the same validation protocol?
- **H06-Q2** · Birch workspace — Which evidence documents a time-ordered validation split?
- **H06-Q3** · Birch workspace — Find the feature omission retraining result.
- **H06-Q4** · Birch workspace — Can permutation importance establish the outcome of retraining without that feature?
