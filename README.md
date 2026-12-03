# ML Workspace

**A local-first workspace that traces a trained model back to the exact data, settings and evaluation that produced it.**

Machine-learning projects pile up files like `dataset_final_v2.csv` and `model_best.pkl`, and weeks later nobody can say which data produced which score. ML Workspace records every run against an immutable dataset snapshot, checks whether two results can be fairly compared, and repeats supported experiments to confirm that the scores match.

It runs entirely on your machine: a local FastAPI process, a SQLite database, and files stored by SHA-256 digest. Training happens in your own Python process on your CPU. After installation, the supported workflow needs no internet connection.

> **Status:** release candidate `0.2.0rc5`. Verified on one Windows machine. Independent installation and a user study are still pending. See [Evidence and limits](#evidence-and-limits).

The screenshots below show the current development dashboard. The quick start uses the tagged rc5 wheel.

<table>
  <tr>
    <td><img src="docs/images/run-explorer-light.png" alt="Run explorer in light mode" /></td>
    <td><img src="docs/images/run-explorer-dark.png" alt="Run explorer in dark mode" /></td>
  </tr>
</table>

## The three questions it answers

1. **Which exact data and settings produced this model?** Each run links to an immutable dataset snapshot, its split, preprocessing, parameters, environment and saved files.
2. **Can these two results be compared fairly?** The service checks that both runs finished, used the same dataset bytes, target, validation rows and metric definitions. When they did not, the dashboard explains why and withholds the score difference.
3. **Can I repeat this experiment and get the same result?** A supported run can be rerun locally. The new run is linked to its parent and reports whether both validation scores match within a declared tolerance.

## Features

- **Immutable dataset snapshots.** Import a CSV (up to 100 MiB) and the exact bytes are preserved under their SHA-256 digest. Identical bytes are stored once, however many versions point to them.
- **Dataset profiling.** Row and column counts, inferred types, finite ranges, blank cells, constant columns and NaN or infinity values, each with a filter in the dashboard.
- **Run tracking** through a Python SDK, a CLI and a REST API: parameters, metrics, artifacts and logs. A failed training run keeps its exception message and final status, and both survive a server restart.
- **Fair comparison.** Compatible pairs show signed differences and fixed-scale score bars. Incompatible pairs show the reason instead.
- **Verified reruns** of the two supported Wine classifiers (logistic regression and decision tree), with a recorded parent, child and match result.
- **Lineage and reproducibility record.** A selectable map from the input snapshot through settings and the run to the saved model and files.
- **Charts on request.** Learning curves from recorded training history with synchronized plots, zoom, pan and PNG export, plus exact-count histograms for numeric columns.
- **Storage integrity check.** A read-only scan that reports missing, damaged, unreferenced and temporary files separately. It never deletes anything.
- **A dashboard built for daily use.** Keyboard search (`Ctrl+K`), light and dark themes, responsive down to a 360 px screen, and a contrast audit across every page.
- **Run identity and evidence.** The explorer shows original and rerun relationships, verification outcomes, exact timestamps, and up to three metric columns per workspace. Open a run to copy its full ID or inspect its parent. [Dashboard guide](docs/dashboard.md)
- **Offline help.** A rule-based Q&A panel answers questions such as "Which dataset trained this model?" from the saved records only.

## A short tour

**Trace a model back to its data.** The Lineage tab follows the arrows from the input dataset and training settings, through the run, to the saved model and files. Select any box to see its IDs, settings or file fingerprints.

![Lineage tab of a logistic regression run](docs/images/lineage.png)

**Compare only what can be compared.** Both runs here used the same recorded data, split rows, target and metric definitions, so the differences are shown. If any of those differed, the page would give the reason and show no difference.

![Comparison of logistic regression and a decision tree on the Wine data](docs/images/compare.png)

**Inspect measured training history.** A learning curve recorded during training, with a shared cursor across series and a PNG export.

![Training and validation log loss over 20 epochs](docs/images/charts.png)

## How it works

```mermaid
flowchart LR
    BROWSER["Browser dashboard"] --> API
    CLI["mlw CLI"] --> API["FastAPI on localhost"]
    TRAIN["Your training script"] --> SDK["Python SDK"]
    SDK --> API
    API --> SERVICE["Workspace service"]
    SERVICE --> DB[("SQLite metadata")]
    SERVICE --> STORE["Filesystem blob store<br/>named by SHA-256"]
```

- The local API owns all writes, so storage rules live in one place. It binds to `127.0.0.1` and checks the browser origin on writes.
- A file is published to storage before the database records it. If the process stops in between, the leftover file is an unreferenced blob that the integrity check reports and that is safe to leave.
- Imports carry an operation ID, so a retried request creates one dataset version, not two.
- Models and other outputs are stored as opaque files. The dashboard never loads a model into Python.

The [architecture guide](docs/architecture.md) and the [decision records](docs/decisions/001-local-foundation.md) give the reasoning behind each choice.

## Quick start (Windows)

The commands below install the release-candidate wheel. Download the wheel and the matching source archive from the [Releases page](../../releases), which carries the example scripts.

1. Install Python 3.12 from the [Python for Windows downloads](https://www.python.org/downloads/windows/), or run `winget install --id Python.Python.3.12 --exact --scope user`. Keep the Python launcher selected.
2. Open a **new, normal** PowerShell window (not as administrator) in a writable local folder such as `$env:LOCALAPPDATA\MLWorkspaceTest`. Put the wheel and the source archive in it. Avoid OneDrive-synced folders, because storage relies on hard links.
3. Check the launcher:

```powershell
py -3.12 --version
```

It should print `Python 3.12.x`. If it prints **No suitable Python runtime found**, run `py -0p` to see what the launcher found, then install Python 3.12 and reopen PowerShell.

4. Install and start:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir ".\ml_workspace_local-0.2.0rc5-py3-none-any.whl[ml]"
tar -xf .\ml_workspace_local-0.2.0rc5.tar.gz
.\.venv\Scripts\mlw.exe init
.\.venv\Scripts\mlw.exe serve
```

Keep this window open and go to <http://127.0.0.1:8000/>. If the port is taken, the command prints one line saying so. Start on another port with `mlw serve --port 8010` and use that port everywhere below.

5. In a second PowerShell window in the same folder, train the two example classifiers:

```powershell
.\.venv\Scripts\python.exe .\ml_workspace_local-0.2.0rc5\examples\classification\train.py --url http://127.0.0.1:8000
```

The script imports the Wine dataset (178 rows, split 106 train, 36 validation and 36 held out), trains both models and prints their validation macro-F1 scores and run IDs.

6. In the dashboard, open the logistic regression run, trace its data and settings on the **Lineage** tab, compare it with the decision tree, then choose **Rerun locally** and watch the new run report that the parent scores reproduced.

To upgrade, stop `mlw serve` first, install the new wheel and start the server again. See [local operations](docs/operations.md) for backups and recovery. Use `Ctrl+C` to stop the server.

## Using it from your own code

Start the server, then point the SDK at its address and log a run from your training script. The [first-run guide](docs/first-run.md) shows a small tracking example that does not need the `ml` extra. The [classification walkthrough](docs/classification.md) shows full training with saved splits and models. To record a learning curve, attach a `metric-history.json` artifact as described in the [chart guide](docs/scientific-charts.md). To keep training logs and failures, see the [run log guide](docs/run-logs.md).

## Evidence and limits

**Checked automatically at `0.2.0rc5`:**

- 52 Python tests and 42 browser tests that drive the real dashboard against a real local API.
- An accessibility scan with axe on every page and run tab, in light and dark themes, at 360×800 and 1366×768, plus targeted checks for focus indicators, control borders and chart readability.
- Ruff, Prettier and the TypeScript build, and `npm audit` with no known vulnerabilities.
- All 11 packaged dashboard files in the wheel match the production build byte for byte (SHA-256).
- Regression tests for faults found during an audit of the dashboard: rejected imports leaving stray files, a search callback resetting the page, focus escaping dialogs, and incomplete storage reports.

**Measured on one machine:** `scripts/measure_overhead.py` times tracking overhead, storage deduplication and the integrity check. Tracking adds a fixed cost per run and did not change model fit time in any run. Method and numbers are in [docs/measurements.md](docs/measurements.md).

**Reproduction:** the supported reruns matched the parent validation accuracy and macro-F1 with an absolute error of 0 on the development machine and in a fresh `pip` install of the release wheel. The declared tolerance is `1e-9`.

**Not yet established:**

- Installation and reruns on a second, independent machine.
- Whether the workflow saves students time or mistakes compared with other tools. The [evaluation protocol](docs/evaluation.md) describes the planned study.

**Known limits:**

- Opening a dataset detail profiles the whole CSV on every visit. A 90–99 MiB file took about 12–13 seconds on the development machine. Profiles are not cached.
- Reruns work only for the two supported Wine recipes, not for arbitrary scripts.
- CSV data and scikit-learn models on the CPU. No deep learning, GPUs or remote execution.
- One trusted user on one machine. There is no authentication, and the server accepts only loopback addresses.
- Pickle model files carry the usual risk: load a model only if you trust whoever produced it.
- Developed and tested on Windows. Other platforms may work but are untested.
- Runs started in the same microsecond can share a timestamp. The run list breaks ties by run ID, so paging stays stable.

## Related tools

MLflow, DVC, ClearML and Weights & Biases are mature projects that cover far more than this one: team features, model registries, pipelines and cloud services. ML Workspace is a small local workflow built around three explicit checks (traceability, comparability and reproducibility) and a short install. A direct comparison with an existing tool on the same tasks is planned and not yet done.

## Repository layout

| Path | Contents |
| --- | --- |
| `src/ml_workspace/` | CLI, SDK, API, workspace service, storage, profiling, comparison, reruns and the packaged dashboard |
| `frontend/` | React and TypeScript dashboard sources and the Playwright tests |
| `examples/` | Wine classification and Iris learning-curve examples |
| `scripts/` | The measurement harness |
| `tests/` | Python tests |
| `docs/` | Guides, architecture, decisions and the project checkpoint log |

## Documentation

| Find | Read |
| --- | --- |
| Verified status, evidence and next checkpoint | [Project checkpoints](docs/checkpoints.md) |
| Find a run, inspect data quality and compare models | [Dashboard guide](docs/dashboard.md) |
| Record training progress and recover a failed run | [Run log guide](docs/run-logs.md) |
| Scientific charts, learning curves and lineage | [Chart guide](docs/scientific-charts.md) |
| Compare two runs or repeat a Wine model | [Comparison and rerun guide](docs/comparison-and-rerun.md) |
| Timing and storage measurements | [Measurements](docs/measurements.md) |
| MVP scope and acceptance criteria | [Development plan](docs/development-plan.md) |
| Components, data flow and storage constraints | [Architecture](docs/architecture.md) |
| REST endpoints, errors and SDK access | [API reference](docs/api.md) |
| Backups, upgrades and recovery | [Local operations](docs/operations.md) |
| Academic validation and evidence collection | [Evaluation protocol](docs/evaluation.md) |

## Development

With Python 3.12 and [uv](https://docs.astral.sh/uv/) installed, from the project root in PowerShell:

```powershell
uv sync --locked --extra dev --extra ml --python 3.12
.\.venv\Scripts\mlw.exe init
.\.venv\Scripts\mlw.exe serve
```

The checks used before each release:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
npm --prefix frontend run test:browser
npm --prefix frontend run build
npm --prefix frontend run format:check
```

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow, the line-ending policy and how to record a checkpoint.

## Roadmap

Planned work includes an independent second-machine install and student pilot, a documented comparison with an existing tool's workflow, reruns for arbitrary scripts, data checks such as leakage and schema drift, Firefox and screen-reader testing, and an optional LLM analyst grounded in recorded evidence.


## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Abhinandan Sambyal.
