# ML Workspace

ML Workspace helps students and individual developers trace a model back to its exact data, settings, and evaluation. Training runs on the user's CPU. A local FastAPI process records experiment metadata in SQLite and preserves files by SHA-256 digest. Installation requires the package dependencies. The supported workflow runs offline after setup.

## Windows release-candidate installation

Install Python 3.12 first from the [Python for Windows downloads](https://www.python.org/downloads/windows/) or run `winget install --id Python.Python.3.12 --exact --scope user`. If you use the python.org installer, keep the Python launcher selected. Open a new normal PowerShell window without administrator privileges and work in a writable local folder such as `$env:LOCALAPPDATA\MLWorkspaceTest`. Put the wheel and matching source archive in that folder.

Run `py -3.12 --version` and check that it prints `Python 3.12.x`. If you see **No suitable Python runtime found**, install Python 3.12 for your user, reopen PowerShell, and run `py -0p` to check that the launcher lists 3.12. If `py` itself is missing, install or repair the Python launcher before continuing.

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir ".\ml_workspace_local-0.2.0rc3-py3-none-any.whl[ml]"
.\.venv\Scripts\python.exe -m pip freeze > pip-freeze.txt
tar -xf .\ml_workspace_local-0.2.0rc3.tar.gz
.\.venv\Scripts\mlw.exe init
.\.venv\Scripts\mlw.exe serve
```

Keep the server terminal open. Once Uvicorn reports that it is running, open [the local dashboard](http://127.0.0.1:8000/). If you see **port already in use** or a bind error, run `.\.venv\Scripts\mlw.exe serve --port 8010` or choose another free port. Use that same port in the browser and in the example's `--url`.

In a second PowerShell window in the same folder, run the Wine example. Replace the URL if you changed the server port.

```powershell
.\.venv\Scripts\python.exe .\ml_workspace_local-0.2.0rc3\examples\classification\train.py --url http://127.0.0.1:8000
```

Open the logistic regression run and select **Rerun locally**. [Tester walkthrough](docs/evaluation.md#second-machine-installation-and-pilot-handoff)

## Windows development setup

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
