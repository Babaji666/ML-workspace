ALTER TABLE runs ADD COLUMN parent_run_id TEXT REFERENCES runs(id);
