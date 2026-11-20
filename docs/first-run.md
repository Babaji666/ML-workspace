# Stage 2 — First run

## What you are learning

The CLI and Python SDK are clients. They send requests to FastAPI, which applies the application's rules and saves metadata in SQLite. Dataset files live separately in managed storage. A run links to a dataset version, and that version identifies the saved bytes by SHA-256.

This separation keeps large files out of the database and gives both command-line and Python users the same storage rules.

## Setup on Windows

Use Python 3.12 or newer and uv. Run these commands from the repository root in PowerShell. A normal Python installation is recommended. The development environment in this session uses the Codex bundled Python because the system launcher points to a missing Python installation.

```powershell
uv sync --locked --extra dev --python 3.12
```

The project environment has already been created for this session. `uv.lock` records exact dependency versions. The `.venv` folder is specific to this computer and must not be copied to another machine.

## Start the local application

In the first terminal, run these commands from the repository root.

```powershell
.venv\Scripts\mlw.exe init
.venv\Scripts\mlw.exe serve
```

The server listens on `http://127.0.0.1:8000`. Open `http://127.0.0.1:8000/docs` for the interactive API documentation. Use Ctrl+C to stop it.

In a second terminal, run the example.

```powershell
.venv\Scripts\python.exe examples\first_run\track.py
```

The output includes the run ID, `COMPLETED` status, `seed` parameter, illustrative `example_score` metric, dataset version ID, and SHA-256 digest. The score is demonstration data. The script performs no training.

Paste the printed run ID when prompted. The same ID works after restarting the server.

```powershell
$runId = Read-Host "Paste the run ID"
.venv\Scripts\mlw.exe show-run $runId
.venv\Scripts\mlw.exe check-storage
```

For a different port, start `serve --port 8010` and pass `--url http://127.0.0.1:8010` before the CLI subcommand. The SDK accepts the URL in `Client(url)`.

## Python SDK

```python
from ml_workspace import Client

with Client() as workspace:
    dataset = workspace.ingest_csv("data.csv", name="my-dataset")
    run = workspace.create_run(dataset["id"], experiment="baseline")
    workspace.log_values(
        run["id"],
        parameters={"seed": 42},
        metrics={"example_score": 0.75},
    )
    workspace.finish_run(run["id"])
    print(workspace.get_run(run["id"]))
```

`WorkspaceAPIError` includes the HTTP status code and error detail. Network failures use httpx exceptions. The SDK does not retry writes automatically. To retry an import safely, supply the same UUID through `operation_id` on each attempt. A fresh operation ID creates a new logical version, even for identical bytes. Creating a run has no automatic retry contract yet.

## Commands

| Command | Purpose |
| --- | --- |
| `mlw init --workspace PATH` | Initialize local storage and apply the schema migration. |
| `mlw serve --workspace PATH` | Serve that workspace on localhost. |
| `mlw ingest data.csv --name example` | Save a dataset version. `--operation-id UUID` supports explicit retries. |
| `mlw start-run --dataset-version ID --experiment baseline` | Start an attempt linked to the saved version. |
| `mlw log ID --parameters JSON --metrics JSON` | Record scalar values. The SDK example avoids shell-specific JSON quoting. |
| `mlw finish-run ID` | Mark a run completed. `--status FAILED` marks it failed. |
| `mlw show-run ID` | Retrieve values and dataset provenance. |
| `mlw check-storage` | Verify referenced blobs and list unreferenced content. |

## Stored data

```text
.ml-workspace/
  workspace.json
  metadata.sqlite3
  blobs/
    first-two-hash-characters/
      full-sha256-digest
```

Snapshots are immutable through the application. Local filesystem access can still change them. `check-storage` verifies referenced content, and starting a run also checks its dataset's hash. Keep backups of the entire workspace while the server is stopped.

## Current limits

- CSV input is UTF-8, optionally with a BOM, comma-separated, with unique nonempty column names and at least one data row. Rows must match the header width. Python's CSV parser also enforces its default field-size limit, approximately 128 KiB per field.
- An imported file can be at most 100 MiB. The HTTP body also has a limit with a small allowance for multipart fields. File copying uses bounded chunks.
- Parameters are JSON scalars. Metrics are finite numbers. A run can record one value per name. Repeating the same value is safe, while changing it returns a conflict. Metric histories and evaluation semantics belong to later stages.
- Finished runs reject new values. Repeating the same finish request is safe. If a training client crashes, explicitly mark the unfinished run failed using the CLI.
- One API process owns a workspace. Use a local filesystem supporting atomic hard links, such as NTFS. Network/shared folders and multiple API processes are outside the tested configuration.
- An invalid CSV or failed metadata operation may leave an unreferenced blob. `check-storage` reports these without deleting files. A crash during copying may leave an `upload-*` temporary file. Inspect such files only after stopping the server. Automated garbage collection is future work.
- For CSV profiles, model artifacts and training, continue to [Stage 3](classification.md).

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check src tests examples
.venv\Scripts\ruff.exe format --check src tests examples
```

Install the development and ML extras to run the full test suite. See the [contributor guide](../CONTRIBUTING.md) for setup. Tests use temporary workspaces and can run offline after installation.

See the [API reference](api.md) for endpoint contracts and the [operations guide](operations.md) for backup and recovery.

## Repository structure

| File or directory | Responsibility |
| --- | --- |
| `src/ml_workspace/storage.py` | Workspace configuration, file snapshots, digest checks, CSV validation. |
| `src/ml_workspace/database.py` and `migrations/` | SQLite connections and versioned schema. |
| `src/ml_workspace/service.py` | Import, run, and integrity rules. |
| `src/ml_workspace/api.py` | HTTP validation, endpoints, and error responses. |
| `src/ml_workspace/sdk.py` | Python client using HTTP. |
| `src/ml_workspace/cli.py` | User commands and local server startup. |
| `tests/` | Integration, failure, concurrency, and installed-command checks. |
| `examples/first_run/` | Small CSV and tracking example. |
