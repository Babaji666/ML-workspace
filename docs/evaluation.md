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

## Second-machine installation and pilot handoff

Give the tester the release-candidate wheel and the matching source archive. The initial dependency installation needs an internet connection.

Install Python 3.12 first from the [Python for Windows downloads](https://www.python.org/downloads/windows/) or run `winget install --id Python.Python.3.12 --exact --scope user`. If you use the python.org installer, keep the Python launcher selected. Open a new normal PowerShell window without administrator privileges and work in a writable local folder such as `$env:LOCALAPPDATA\MLWorkspaceTest`. Put the wheel and matching source archive in that folder.

Run `py -3.12 --version` and check that it prints `Python 3.12.x`. If you see **No suitable Python runtime found**, install Python 3.12 for your user, reopen PowerShell, and run `py -0p` to check that the launcher lists 3.12. If `py` itself is missing, install or repair the Python launcher before continuing.

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir ".\ml_workspace_local-0.2.0rc4-py3-none-any.whl[ml]"
.\.venv\Scripts\python.exe -m pip freeze > pip-freeze.txt
tar -xf .\ml_workspace_local-0.2.0rc4.tar.gz
.\.venv\Scripts\mlw.exe init
.\.venv\Scripts\mlw.exe serve
```

Keep the server terminal open. Once Uvicorn reports that it is running, open [the local dashboard](http://127.0.0.1:8000/). If you see **port already in use** or a bind error, run `.\.venv\Scripts\mlw.exe serve --port 8010` or choose another free port. Use that same port in the browser and in the example's `--url`.

In a second normal PowerShell window in the same folder, run the Wine example from the unpacked archive. Replace the URL if you changed the server port.

```powershell
.\.venv\Scripts\python.exe .\ml_workspace_local-0.2.0rc4\examples\classification\train.py --url http://127.0.0.1:8000
```

Open the logistic regression run in the dashboard and select **Rerun locally**. Record the absolute validation accuracy and macro-F1 errors from the rerun result. Keep `pip-freeze.txt` with the results. Restart the server from the same folder and confirm that the run IDs, scores and logs are still available. Record a same-machine rehearsal separately from a second-machine observation.

For each pilot task, record an anonymous participant code, tool and version, task order, success, seconds, incorrect conclusions, and help requested. Record installation or dependency failures as outcomes. Keep machine details and raw timings alongside the summary so the study can be repeated.
