# Local operations

Use this runbook for the single-user workspace. The [first-run guide](first-run.md) shows how to start the API. The default `.ml-workspace` path is relative to the launch directory. To reopen a custom workspace, use the same path with `mlw serve --workspace`.

## Backup and restore

1. Stop the API with Ctrl+C in its terminal.
2. Copy the entire workspace directory to a fresh backup location. Keep its configuration, SQLite database, and `blobs/` directory together. Record the app revision and schema version when available.
3. To verify or recover a backup, copy it to a fresh workspace directory and start a compatible app against that copy. Use a separate port if the original API is running.
4. Run `mlw --url http://127.0.0.1:8010 check-storage` if the restored instance uses port 8010. Retrieve a known completed run and verify its dataset and artifacts before relying on the copy.

## Upgrade and rollback

Stop the running `mlw serve` process, back up the workspace, install the desired app revision, and restart `mlw serve` after the upgrade. Startup applies pending SQLite migrations. Verify integrity and read back a run created before the upgrade. If the upgrade fails, keep the affected directory for diagnosis, restore the backup into a fresh directory, and start the previous app revision against it. The backup reflects the workspace as of the time it was copied.

Version `0.2.0rc1` upgrades the database from schema 3 to 4. Older runs can have an empty Logs tab. For a release check, open a restored copy, read an existing run and compare its scores and artifact fingerprints with the original. A failed run recorded through `Client.tracked_run` should retain its final error when the server restarts.

The schema 4 to 5 upgrade is one-way. Stop the server and back up the entire workspace before opening it with the updated application. To return to rc4, use a fresh copy of the pre-upgrade backup. Changes made after the upgrade belong to the schema-5 workspace.

The ownership lock applies to `mlw serve`. The `init` command opens the directory directly and can apply migrations, so stop the server before using a newer CLI on an existing workspace. Commands such as `show-run`, `start-run` and `check-storage` use the API at the global `--url` address.

## Troubleshooting

| Symptom | Checks and recovery |
| --- | --- |
| `Port <n> is already in use. Start with --port <another number>.` | Start the same workspace on a free port, for example `mlw serve --port 8010`. Use that port in the browser and in any CLI or SDK URL. The failed command exits before printing a dashboard link or startup confirmation. |
| This workspace already has a running server | Reuse the existing server or stop it before restarting. A separate workspace can run on another port. The OS releases the workspace lock when the serving process exits. Leave the lock file in place. |
| Browser reports `ERR_CONNECTION_REFUSED` | Start `mlw serve` from a PowerShell window you control and keep it running. Use the workspace path and port from the [dashboard guide](dashboard.md). Startup errors appear in that terminal. |
| Opening `frontend/index.html` shows startup instructions | Follow the local dashboard link and keep `mlw serve` running. FastAPI serves the built interface and its data from the same address. |
| API unreachable from the SDK or CLI | Open `/api/v1/health` on the server's local port. Verify the SDK base URL or CLI `--url`. |
| Browser shows 404 at the workspace root | Verify the port and restart the API using the dashboard-enabled project revision. |
| Dashboard is empty | Check the workspace path used by the server. A new workspace starts with zero runs. Run the Wine example against the same local URL to populate it. |
| Browser rerun is unavailable | Open a completed supported Wine baseline, install the ML extra and start the server with `mlw serve`. Match the Python and dependency versions shown under Configuration. The run page also gives the CLI command for a separately installed environment. |
| Browser rerun returns busy, times out or loses its connection | One browser fit can run at a time. Choose **Recover rerun** on the parent to check the same attempt, even after a page reload. A worker times out after 180 seconds. If the attempt is still running, inspect its saved logs and confirm the trainer stopped before manually marking it failed. |
| Dashboard rejects a hostname or write | Open the dashboard using `127.0.0.1` or `localhost` on its configured port. Use the same origin for reads and writes. |
| Windows cannot replace `mlw.exe` | Stop the running API before syncing or reinstalling. |
| `Run does not exist` | Use the actual returned ID and confirm the API is serving the intended workspace. |
| Run stays `RUNNING` after interruption | Confirm the trainer has stopped. Read `mlw show-logs ID`, then use `mlw finish-run ID --status FAILED --error-message "Trainer stopped before completion"` with the actual run ID and observed reason. See [run log recovery](run-logs.md). |
| Unreferenced blobs or temporary uploads | Safe to leave. A published blob can belong to an import awaiting its database commit. A temporary path can be an active upload. Let writers finish and repeat the check before investigating persistent warnings. |
| Missing or corrupt blob | Stop the API and verify a backup before switching to it. Record the affected digest and failed operation. |

For a reproducible bug report, capture the command, sanitized error, application and Python versions, and the smallest shareable input that reproduces it.


### Reading a storage check

`mlw check-storage` prints the complete JSON report and exits 0 for healthy scans and warnings. For integrity faults it prints the complete report and exits 1. If the scan cannot finish, it exits nonzero with an error. Check server availability, read permissions and database access, then retry.

For missing or damaged files, preserve the complete report, stop writers and the server, and retain the affected workspace. Restore a known backup to a separate directory. Verify that copy and read a known dataset and artifact before switching. Scanning never repairs, moves or deletes files.

A scan reads every referenced byte to recompute SHA-256 and enumerates stored files. Time and disk traffic grow with referenced data size and file count. Schedule large scans outside heavy training or imports. The metadata and filesystem observations occur at different times, so repeat during a quiet period for a stable inventory.
