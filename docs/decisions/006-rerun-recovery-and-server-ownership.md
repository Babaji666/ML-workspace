# Rerun recovery and workspace ownership

## Decision

The dashboard keeps a pending operation UUID per parent in browser storage. The rerun endpoint accepts it as an optional query parameter. The worker binds the UUID to its child in the SQLite transaction that creates the run. Recovery reads the existing child and its verified reproduction report, so a lost HTTP response does not repeat a completed fit. A pending or interrupted child remains attached to its operation. A failed child stays visible in the history and a subsequent deliberate rerun uses a fresh UUID.

`mlw serve` acquires an exclusive OS lock in the resolved workspace before migrating its database. The handle is held for the lifetime of the server. The file remains in place and the OS releases ownership on process exit. The lock is cooperative and applies to servers using this CLI. Separate workspace directories can still be served concurrently.

## Trade-offs

A run can stay in the Running state when its trainer dies. The server cannot infer that an external trainer stopped, so the dashboard directs the user to inspect logs and confirm termination before marking it failed. Browser recovery after reload depends on retaining the operation UUID at the same dashboard origin. Direct API callers can persist and reuse their own UUID. Existing rerun callers without a UUID keep their prior behavior.
