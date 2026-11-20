CREATE TABLE datasets (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE blobs (
    digest TEXT PRIMARY KEY,
    size_bytes INTEGER NOT NULL CHECK(size_bytes >= 0)
);
CREATE TABLE dataset_versions (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL REFERENCES datasets(id),
    digest TEXT NOT NULL REFERENCES blobs(digest),
    source_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    operation_id TEXT NOT NULL UNIQUE
);
CREATE TABLE experiments (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE runs (
    id TEXT PRIMARY KEY,
    experiment_id TEXT NOT NULL REFERENCES experiments(id),
    dataset_version_id TEXT NOT NULL REFERENCES dataset_versions(id),
    status TEXT NOT NULL CHECK(status IN ('RUNNING', 'COMPLETED', 'FAILED')),
    started_at TEXT NOT NULL,
    ended_at TEXT
);
CREATE TABLE parameters (
    run_id TEXT NOT NULL REFERENCES runs(id),
    name TEXT NOT NULL,
    value_json TEXT NOT NULL,
    PRIMARY KEY(run_id, name)
);
CREATE TABLE metrics (
    run_id TEXT NOT NULL REFERENCES runs(id),
    name TEXT NOT NULL,
    value REAL NOT NULL,
    PRIMARY KEY(run_id, name)
);
CREATE INDEX runs_dataset_version ON runs(dataset_version_id);
CREATE TRIGGER dataset_versions_no_update BEFORE UPDATE ON dataset_versions
BEGIN SELECT RAISE(ABORT, 'dataset versions are immutable'); END;
CREATE TRIGGER dataset_versions_no_delete BEFORE DELETE ON dataset_versions
BEGIN SELECT RAISE(ABORT, 'dataset versions are immutable'); END;
