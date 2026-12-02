"""SQLite connections and ordered, transactional schema migrations."""

import sqlite3
from contextlib import contextmanager
from importlib.resources import files
from typing import Iterator

from ml_workspace.errors import InvalidInput
from ml_workspace.storage import Workspace


class Database:
    def __init__(self, workspace: Workspace):
        self.path = workspace.database

    @contextmanager
    def connect(self, *, read_only: bool = False) -> Iterator[sqlite3.Connection]:
        target = self.path.as_uri() + "?mode=ro" if read_only else self.path
        connection = sqlite3.connect(target, timeout=10, uri=read_only)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def migrate(self) -> None:
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            migrations = [
                "001_initial.sql",
                "002_artifacts.sql",
                "003_reruns.sql",
                "004_run_logs.sql",
                "005_rerun_operations.sql",
            ]
            if version > len(migrations):
                raise InvalidInput("Database was created by a newer application version.")
            for index in range(version, len(migrations)):
                script = files("ml_workspace").joinpath("migrations", migrations[index]).read_text()
                connection.executescript(
                    f"BEGIN IMMEDIATE;\n{script}\nPRAGMA user_version = {index + 1};\nCOMMIT;"
                )
