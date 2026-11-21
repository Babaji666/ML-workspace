CREATE TABLE run_logs (
    sequence INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES runs(id),
    event_id TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR')),
    message TEXT NOT NULL CHECK (length(message) BETWEEN 1 AND 4096),
    UNIQUE (run_id, event_id)
);
CREATE INDEX run_logs_by_run ON run_logs(run_id, sequence);
