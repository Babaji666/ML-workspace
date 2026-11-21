# Evaluation protocol

The academic question is whether the workspace helps students trace, compare, and reproduce a small tabular ML experiment with less effort and fewer mistakes. The Wine example verifies the local workflow. A comparative study remains planned.

Stage 4 measures a rerun by absolute validation accuracy and macro-F1 error against its parent, with a tolerance of `1e-9` for each. See [recorded results](checkpoints.md). This is a correctness check on one machine. The student workflow study measures a separate outcome.

The chart workflow uses an offline Iris training loop. Check the last validation accuracy against the saved scalar, inspect a shared epoch across two plots, change the metric and range, hide a series, and export a PNG. A scalar-only run shows the missing-history explanation. An incompatible pair withholds the comparison chart. The automated budget allows 120 KiB of gzipped entry JavaScript and zero chart-renderer requests on the opening route. This measures bundle size independently of machine speed.

The Stage 5 browser tests exercise two matched baselines and a deliberately different validation split. The expected result for the different split is a visible reason and zero displayed delta columns. Other tasks verify a downloadable artifact against its digest, trace an actual rerun to its parent, and locate known missing, constant and non-finite values in an imported CSV. The suite checks for browser errors and off-origin requests. The [dashboard walkthrough](dashboard.md) is the participant-facing reference.

1. Record tool versions, hardware, operating system, dataset digest, code revision, split, metric definitions, and setup instructions. Use the same dataset and evaluation conditions in each workflow.
2. Pilot the tasks. Select at least one documented baseline, such as MLflow with a local dataset snapshot workflow or DVC with experiment tracking. Record which options and instructions participants receive.
3. Ask participants to track a run, identify the inputs behind a model, interpret a comparison with changed validation rows, and reproduce an eligible run. Use a fixed scoring rubric. Alternate tool order when feasible and report the sample size and order.
4. Measure platform overhead with repeated runs of the same training code, with and without tracking. Report the setup and keep timing separate from participant performance.

| Measure | Evidence |
| --- | --- |
| Setup and first tracked run | Elapsed time, completion, and errors |
| Provenance retrieval | Correct dataset, code, settings, split, and environment identified, plus elapsed time |
| Fair comparison | Whether the participant spots a mismatch and explains its effect |
| Dataset inspection | Whether the participant identifies the seeded column issues and opens a run linked to that exact snapshot |
| Reproduction | Successful reruns out of eligible attempts, with reasons for ineligible runs and failures |
| Tracking cost | Repeated timing and bytes stored when identical content is imported more than once |

Keep validation scores separate from usability and platform reproducibility results. Reserve held-out rows for final evaluation. Declare the match tolerance before measuring rerun outcomes. Document what existing tools support and use observations to substantiate workflow claims.
