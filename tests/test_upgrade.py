from importlib.resources import files

from ml_workspace.database import Database
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace


def test_stage_two_run_survives_upgrade(tmp_path):
    workspace = Workspace.initialize(tmp_path)
    database = Database(workspace)
    with database.connect() as conn:
        sql = files("ml_workspace").joinpath("migrations", "001_initial.sql").read_text()
        conn.executescript(sql)
        conn.execute("PRAGMA user_version=1")
        conn.execute("INSERT INTO datasets VALUES ('d','data')")
        conn.execute("INSERT INTO blobs VALUES ('hash', 31)")
        conn.execute("INSERT INTO dataset_versions VALUES ('v','d','hash','data.csv','then','op')")
        conn.execute("INSERT INTO experiments VALUES ('e','first')")
        conn.execute("INSERT INTO runs VALUES ('r','e','v','COMPLETED','then','later')")
        conn.execute("INSERT INTO metrics VALUES ('r','example_score',0.75)")
    database.migrate()
    result = WorkspaceService(workspace).run("r")
    assert result["dataset_version_id"] == "v"
    assert result["metrics"] == {"example_score": 0.75}
    assert result["artifacts"] == []
    assert result["parent_run_id"] is None
    assert WorkspaceService(workspace).list_logs("r", 0, 50)["items"] == []
