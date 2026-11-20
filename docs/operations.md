# Local operations

Use this runbook for the single-user workspace. The [first-run guide](first-run.md) shows how to start the API. The default `.ml-workspace` path is relative to the launch directory. To reopen a custom workspace, use the same path with `mlw serve --workspace`.

## Backup and restore

1. Stop the API with Ctrl+C in its terminal.
2. Copy the entire workspace directory to a fresh backup location. Keep its configuration, SQLite database, and `blobs/` directory together. Record the app revision and schema version when available.
3. To verify or recover a backup, copy it to a fresh workspace directory and start a compatible app against that copy. Use a separate port if the original API is running.
4. Run `mlw --url http://127.0.0.1:8010 check-storage` if the restored instance uses port 8010. Retrieve a known completed run and verify its dataset and artifacts before relying on the copy.

## Upgrade and rollback

Stop the API, back up the workspace, install the desired app revision, and start it. Startup applies pending SQLite migrations. Verify integrity and read back a run created before the upgrade. If the upgrade fails, keep the affected directory for diagnosis, restore the backup into a fresh directory, and start the previous app revision against it. The backup reflects the workspace as of the time it was copied.

## Troubleshooting

| Symptom | Checks and recovery |
| --- | --- |
| API unreachable | Check whether the server is running and open `/api/v1/health` on its local port. Verify the SDK base URL or CLI `--url`. |
| Windows cannot replace `mlw.exe` | Stop the running API before syncing or reinstalling. |
| `Run does not exist` | Use the actual returned ID and confirm the API is serving the intended workspace. |
| Run stays `RUNNING` after interruption | Confirm the trainer is stopped, then use `mlw finish-run ID --status FAILED` with the actual run ID. |
| Unreferenced blobs | Run `mlw check-storage` after imports finish. Record the report and inspect with the API stopped. The check leaves files in place. |
| Missing or corrupt blob | Stop the API and verify a backup before switching to it. Record the affected digest and failed operation. |

For a reproducible bug report, capture the command, sanitized error, application and Python versions, and the smallest shareable input that reproduces it.
