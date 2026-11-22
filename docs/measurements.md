# Local measurement harness

From the repository root, use the development environment with the `ml` extra installed.

```powershell
python scripts/measure_overhead.py --notes "Plugged in, high-performance plan, heavy apps closed"
```

Plug in the machine, select the high-performance power plan, and close heavy applications before measuring. Keep those settings consistent between runs. On Windows the harness attempts to capture the active power plan, battery status and charge. Use `--notes` to record AC power, background activity or any other circumstances that matter. Unavailable values appear as null in JSON.

Use `--help` for the full configuration. Defaults are 10 tracking pairs with seed 42, deduplication counts of 1, 5 and 10 versions, and integrity counts of 1, 10 and 50 small files with five scans each. The scaling case uses ten files of about 10 MiB each. All counts, the large-file size, and the relative output folder are configurable.

## What the timers measure

- **Tracking.** The baseline is the same training code with tracking calls replaced by no-ops and the CSV supplied from memory. Each measured run executes the existing Wine example with its logistic regression and decision tree pipelines, including split and artifact generation. The tracked condition uses the SDK over real loopback HTTP. One child process binds an OS-assigned free loopback port other than 8000 and serves a distinct app mounted for each fresh workspace. Workspace initialization, server startup and readiness checks happen before timing. Each condition has one discarded warm-up, and their order alternates across measured pairs. End-to-end milliseconds include the work in the example. Training-only milliseconds sum the two pipeline fits, including fitted preprocessing, and exclude prediction, evaluation and tracking. Paired differences are tracked milliseconds minus untracked milliseconds. A percentage is misleading for a workload this small because even a few milliseconds can produce a large ratio.
- **Deduplication.** Every version imports the identical Wine CSV under a single dataset name with a fresh operation ID. Logical bytes count every version. Blob bytes sum the actual stored file lengths, and the physical blob count counts stored files. SQLite file size is reported separately. These are file lengths, not filesystem allocation or directory overhead.
- **Integrity.** Each case contains distinct valid CSVs. Small files target 16 KiB each. The scaling case varies stored bytes while keeping the default file count at ten. The timer covers the SDK request, server scan and response. Ingestion is outside that timer. The first scan is reported separately from subsequent scans. Ingestion can populate the OS file cache before the first scan, so this is not a cold-cache benchmark.

## Reading and publishing results

The ignored `work/measurements/<timestamp>` folder contains `results.json` and `results.md`. The JSON records raw measurements, configuration and notes, OS, CPU, RAM, Python, installed package versions, Git revision and worktree status. The tables give sample sizes and absolute milliseconds. Treat the numbers as descriptive measurements of that machine and workload. They do not establish statistical significance.

To publish a result, deliberately copy the selected Markdown tables into a tracked documentation file. Include the run's Git revision, machine, power settings, sample sizes and methodological limits with the numbers. Review the documentation diff before staging it. Temporary workspaces and raw result folders can stay local.


## Request breakdown and heavier workload

The client times each HTTP request from dispatch through reading the complete response body. This includes loopback transport and server work. The breakdown separates dataset transfer, run creation, parameter and metric logging, run messages, artifact uploads and finish. Uploaded bytes are HTTP request-body bytes, including multipart framing and JSON. JSON keeps each request, model-run totals and shared dataset traffic. The Markdown reports per-request and per-trial timing distributions and per-trial traffic. The request timers do not account for all client-side work in the end-to-end timer.

Median, minimum and maximum come first in the detailed tables. Mean and sample standard deviation follow. Trials above three times their positive group median are identified by pair and position. A paired difference has a pair number and no individual trial position. Later integrity scans are compared within each case, separately from its first scan. The order-effect tables split the paired differences by whether tracking ran first or second.

The synthetic RandomForest defaults to five measured pairs, one discarded warm-up per condition, 24,000 rows and 16 features with 50 trees on one training thread. The shared CSV is generated before timing. Use the reported fit time to check the roughly 2–10 second target on your machine. Use the forest row and tree options to adjust the workload. This comparison also changes CSV and artifact sizes and the number of HTTP calls. It can show whether overhead differs between these workloads, but it cannot isolate training duration as the cause.

Pass `--fsync-check` to record the temporary data folder's volume and filesystem when available. On Windows it also checks Defender path exclusions if the current account can read them and checks the OneDrive roots advertised to the process. Unknown values appear as null. The option reads settings and leaves Defender, sync and filesystem configuration alone. Use `--notes` for known sync tools or exclusions that automatic detection misses.
