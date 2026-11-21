# ML Workspace

ML Workspace helps students and individual developers trace a model back to its exact data, settings, and evaluation. Training runs on the user's CPU. A local FastAPI process records experiment metadata in SQLite and preserves files by SHA-256 digest. Installation requires the package dependencies. The supported workflow runs offline after setup.

## Quick start on Windows

From the project root in PowerShell, with Python 3.12 and uv available:

```powershell
uv sync --locked --extra ml --python 3.12
.\.venv\Scripts\mlw.exe init
.\.venv\Scripts\mlw.exe serve
```

Open [the local dashboard](http://127.0.0.1:8000/) in your browser. To populate a new workspace with two real baseline runs, run the following in a second PowerShell terminal from the same directory.

```powershell
.\.venv\Scripts\python.exe examples\classification\train.py
```

The example trains two classifiers from one saved Wine CSV snapshot and prints their validation scores and run IDs. Use the [classification walkthrough](docs/classification.md) to inspect their artifacts. The [first-run guide](docs/first-run.md) also offers a smaller tracking example that works without the ML extra.

## Project reference

| Find | Read |
| --- | --- |
| Verified status, evidence, and next checkpoint | [Project checkpoints](docs/checkpoints.md) |
| Find a run, inspect data quality and compare models in the browser | [Dashboard guide](docs/dashboard.md) |
| Record training progress and recover a failed run | [Run log guide](docs/run-logs.md) |
| Open scientific charts, record a real learning curve and inspect lineage | [Chart guide](docs/scientific-charts.md) |
| Compare two runs or repeat a Wine model | [Comparison and rerun guide](docs/comparison-and-rerun.md) |
| MVP scope and acceptance criteria | [Development plan](docs/development-plan.md) |
| Components, data flow, and storage constraints | [Architecture](docs/architecture.md) and [decision record](docs/decisions/001-local-foundation.md) |
| REST endpoints, errors, and SDK access | [API reference](docs/api.md) |
| Backups, upgrades, and recovery | [Local operations](docs/operations.md) |
| Academic validation and evidence collection | [Evaluation protocol](docs/evaluation.md) |
| Developer setup, checks, and documentation updates | [Contributing](CONTRIBUTING.md) |
