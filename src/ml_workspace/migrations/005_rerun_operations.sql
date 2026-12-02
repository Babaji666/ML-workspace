CREATE TABLE rerun_operations (
    operation_id TEXT PRIMARY KEY NOT NULL,
    run_id TEXT NOT NULL UNIQUE REFERENCES runs(id)
);
