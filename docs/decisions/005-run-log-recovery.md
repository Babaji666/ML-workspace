# 005 · Store training failures with run status

**Accepted on 2026-11-21 for the local release candidate.**

A student who returns to a failed experiment needs the last recorded error, including after a dashboard restart. A file attachment can hold an existing trainer log, but a crash between writing the attachment and updating the run would leave either half missing.

Keep short, explicit training messages in a SQLite table keyed to the run. Give each accepted entry a sequence number and server timestamp. Finishing a tracked run with a training exception inserts the final error and marks the run failed within one database transaction. An event key makes network retries idempotent. Earlier runs still work with an empty event history.

A trainer chooses which progress messages to send. Large system logs remain ordinary artifacts. A hard kill can prevent the trainer from sending its final event. The runbook explains how to inspect the stored messages and close an interrupted run manually. See [run log recovery](../run-logs.md) and [local operations](../operations.md).
