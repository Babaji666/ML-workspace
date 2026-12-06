# Train two classifiers locally

From the project root, stop your Stage 2 API with Ctrl+C in its terminal. Windows can lock the executable while it is running. Install the ML extra and restart the API for the same workspace.

```powershell
uv sync --locked --extra dev --extra ml
.\.venv\Scripts\mlw.exe serve
```

Startup adds the artifact table to existing Stage 2 databases. Existing run IDs still work. If you originally specified a workspace path, pass the same path to `serve --workspace`.

Run the example in a second terminal.

```powershell
.\.venv\Scripts\python.exe examples\classification\train.py
```

The example exports the Wine dataset bundled with scikit-learn to CSV and reads the saved version back through the local API. Both models use the same 106 training rows. Logistic regression learns its feature scales from those rows. The decision tree uses the original feature values. Both are scored on 36 validation rows, with 36 rows held aside for a future final test. Macro-F1 gives each cultivar equal weight.

To inspect either run, paste one ID printed by the script at the PowerShell prompt below.

```powershell
$runId = Read-Host "Paste the run ID"
.\.venv\Scripts\mlw.exe show-run $runId
```

Each run keeps its fitted pipeline in `model.pkl`, training code in `train.py`, exact row positions in `split.json`, and feature list, estimator settings, environment and evaluation details in `manifest.json`. Split positions start at zero after the CSV header. Only load pickle files from a trusted producer.

The unreleased Stage 7.1 trainer and supported rerun also record `validation-predictions.v1.json`. It contains one result per validation row, with the actual and predicted classes and class probabilities. Existing rc6 runs retain their original evidence. See the [prediction artifact contract](decisions/005-validation-predictions.md) for identity, verification, and versioning.

The SDK exposes `dataset_profile(version_id)`, `dataset_bytes(version_id)`, `log_artifact(run_id, path)` and `artifact_bytes(run_id, name)`. The profile counts rows, columns and blank cells, and infers numeric or text columns on demand. Byte downloads load the file into client memory. The server treats model files as opaque bytes.
