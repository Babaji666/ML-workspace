# Recover a failed training run

Open a failed run in the explorer and choose **Read failure logs**, or open the **Logs** tab on any run. Each message has a level, server timestamp and a position in the log. **Refresh logs** reloads the current page. **Next messages** advances through groups of 50. Existing text attachments remain under **Artifacts**.

## Capture progress and training exceptions

```python
from ml_workspace import Client


def fit_tracked(dataset_version_id, estimator, x_train, y_train):
    with Client() as client:
        with client.tracked_run(dataset_version_id, "classifier-training") as run_id:
            client.log_message(run_id, "Starting estimator.fit")
            estimator.fit(x_train, y_train)
            client.log_message(run_id, "Training completed")
        return run_id
```

Both Wine baseline fits, supported Wine reruns and the Iris learning-curve example use this context manager. It creates a run and marks a normal exit completed. Pass `parent_run_id` when recording a rerun. When training raises an exception, it records the exception type and message and marks the run failed in one SQLite transaction. It then re-raises the original exception. If the local service cannot confirm that write, the raised exception carries a note with the run ID. Inspect that run before retrying. A power loss or hard process kill can leave a run running. Messages already accepted by the API survive a restart.

Messages are explicit and stored locally as plain text. The exception message can include values supplied by the training library. Keep credentials and sensitive samples out of log messages. The SDK leaves standard output, standard error and the application's logging configuration under the trainer's control.

The [storage decision](decisions/005-run-log-recovery.md) explains how the workspace handles interrupted writes and retries.

## Use the CLI

Substitute an actual run ID. Append while the run is active and read its messages at any later point.

```powershell
mlw log-message RUN_ID "Preparing the validation split" --level INFO
mlw finish-run RUN_ID --status FAILED --error-message "The target column is missing."
mlw show-logs RUN_ID --limit 50
```

Use the returned `next_after` value with `--after` when `has_more` is true. The SDK equivalent is `client.run_logs(run_id, after=cursor, limit=50)`. A retry using the same event UUID and identical message returns the first accepted event. Use `--event-id` or the SDK's `event_id` argument when a client may need to retry after losing the response.

Levels are DEBUG, INFO, WARNING and ERROR. A message must contain visible text, fit within 4,096 characters and contain no NUL character. The API accepts 1–100 messages per read. Terminal runs reject new events and keep their saved history.
