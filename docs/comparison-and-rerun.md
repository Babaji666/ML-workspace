# Compare and repeat Wine runs

Use the two IDs printed by the [Wine example](classification.md). If a server from an earlier stage is running, stop it, back up the workspace using the [operations guide](operations.md), then restart the updated `mlw serve` against the same directory. Run these commands in a second PowerShell terminal with the ML extra installed.

```powershell
$left = Read-Host "Paste the logistic regression run ID"
$right = Read-Host "Paste the decision tree run ID"
.\.venv\Scripts\mlw.exe compare $left $right
.\.venv\Scripts\mlw.exe rerun $left
```

## Read a comparison

Both sides include the recorded metrics. A delta is the right score minus the left score. An accuracy delta of −0.0833 means the right model correctly classified three fewer of the 36 validation rows. It does not establish which individual predictions differed.

The service checks completed status, the manifest, the recorded source identity, the split and the two validation scores. It requires consistent dataset fingerprints, a common target, matching evaluation definitions and identical ordered partitions. Separate dataset version IDs can identify the same CSV bytes. Feature selection, preprocessing, model settings, code and runtime changes appear under `differences`. These comparisons describe observed results. They cannot isolate the cause of a change when several settings vary.

For incompatible or incomplete records, read `reasons`. The response sets `comparable` to false and returns an empty delta map. A missing run ID gives HTTP 404. A corrupt evidence blob gives an integrity error. Comparison reads the recorded evaluation protocol and trusts the producer's description of the training process.

## Read a rerun

Retraining uses the local Python environment, the verified dataset snapshot and the original row order. The installed recipe fits the selected model on the saved training rows, then predicts the validation rows. The held-out test rows stay reserved. The two supported configurations are the example's scaled logistic regression and depth-three decision tree, both seeded with 42.

The command checks the original source fingerprint, settings, Python version and five recorded package versions before creating a new run. Use the environment recorded in the manifest if a version differs. A platform change is recorded in the child and visible in comparison. The workflow requires the saved data, manifest, split and recognized source. It never executes an uploaded script or opens a saved pickle.

`parent_run_id` identifies the original. `run_id` identifies the new attempt. Each finished rerun has its own fitted pipeline, source, manifest, split and `reproduction.json`. A match requires both absolute score differences to be at most `1e-9`. A successfully executed fit with different scores is recorded as completed with `matched: false`. Automation should read that field. A training or upload exception after creation attempts to mark the child failed.

The result measures agreement of validation accuracy and macro-F1. Equal aggregate scores can hide different predictions. This checkpoint was tested on one machine. Older tracking-only runs remain readable and report their missing prerequisites.

Python callers can use `client.compare_runs(left, right)` and `client.rerun(run_id)` inside a `Client` context manager.
