"""Browser-facing read contracts, including records made before a manifest was required."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.sdk import Client, WorkspaceAPIError
from ml_workspace.storage import Workspace


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Workspace.initialize(tmp_path / "workspace").root)) as http:
        with Client(transport=httpx.MockTransport(http.send)) as sdk:
            yield sdk


def snapshot(client, folder, name="crops"):
    path = folder / "example.csv"
    path.write_text("a,b\n1,\n2,x\n3,y\n", encoding="utf-8")
    return client.ingest_csv(path, name)


def test_tied_run_times_have_repeatable_reverse_page_order(client, tmp_path, monkeypatch):
    version = snapshot(client, tmp_path)
    instant = "2026-01-01T00:00:00.123456+00:00"
    monkeypatch.setattr("ml_workspace.service.timestamp", lambda: instant)
    runs = [client.create_run(version["id"], "tied") for _ in range(63)]
    assert {run["started_at"] for run in runs} == {instant}
    ids = sorted(run["id"] for run in runs)
    for sort, expected in (("oldest", ids), ("newest", ids[::-1])):
        for _ in range(2):
            seen = []
            for offset in range(0, 70, 10):
                page = client.list_runs(sort=sort, limit=10, offset=offset)
                assert page["total"] == 63
                actual = [item["id"] for item in page["items"]]
                assert actual == expected[offset : offset + 10]
                seen.extend(actual)
            assert seen == expected
            assert len(set(seen)) == 63


def test_explorer_pages_filters_and_counts(client, tmp_path):
    assert client.overview()["runs"] == 0
    assert client.list_runs()["items"] == []
    data = snapshot(client, tmp_path)
    download = client.http.get(f"/api/v1/dataset-versions/{data['id']}/content")
    assert download.headers["content-disposition"] == 'attachment; filename="example.csv"'
    original = client.create_run(data["id"], "trial_100%")
    score = 0.9181818181818182
    client.log_values(
        original["id"],
        parameters={"model": "tree", "enabled": True, "seed": 0},
        metrics={"f1": score},
    )
    client.finish_run(original["id"])
    child = client.create_run(data["id"], "trial_100%", parent_run_id=original["id"])
    other = client.create_run(snapshot(client, tmp_path, "other")["id"], "trialx100")
    client.finish_run(other["id"], "FAILED")
    assert client.overview() == {
        "runs": 3,
        "running": 1,
        "failed": 1,
        "completed": 1,
        "datasets": 2,
        "dataset_versions": 2,
        "experiments": 2,
        "artifacts": 0,
    }
    page = client.list_runs(q="_100%", limit=1, sort="oldest")
    assert page["total"] == 2 and page["limit"] == 1 and page["offset"] == 0
    item = page["items"][0]
    assert item["id"] == original["id"]
    assert item["parameters"] == {"model": "tree", "enabled": True, "seed": 0}
    assert item["metrics"] == {"f1": score}
    assert client.list_runs(q="tree", status="FAILED")["total"] == 0
    assert client.list_runs(q="tree", status="COMPLETED")["total"] == 1
    assert client.list_runs(parent_run_id=original["id"])["items"][0]["id"] == child["id"]
    assert (
        client.list_runs(experiment_id=original["experiment_id"], sort="oldest", limit=1, offset=1)[
            "items"
        ][0]["id"]
        == child["id"]
    )
    assert client.list_runs(dataset_version_id=data["id"], offset=2)["items"] == []
    assert client.list_experiments(q="100%")["items"][0]["run_count"] == 2
    assert client.list_dataset_versions(q="crops")["items"][0]["run_count"] == 2
    assert client.list_dataset_versions(q=data["digest"])["total"] == 2
    assert client.dataset_profile(data["id"])["summary"] == {
        "missing_cells": 1,
        "columns_with_missing": 1,
        "total_cells": 6,
        "constant_columns": 0,
        "all_blank_columns": 0,
        "non_finite_cells": 0,
    }
    with pytest.raises(WorkspaceAPIError) as exc:
        client.list_runs(limit=101)
    assert exc.value.status_code == 422


def test_snapshot_quality_counts_are_valid_json_for_nonfinite_and_mixed_columns(client, tmp_path):
    path = tmp_path / "quality.csv"
    path.write_text(
        "a,device,b,c,mixed,empty\n1,s1,NaN,2,no,\n ,s1,inf,2.0,-inf,\n3,,5,2,0,\n",
        encoding="utf-8",
    )
    version = client.ingest_csv(path, "observations")
    report = client.dataset_profile(version["id"])
    columns = report["columns"]
    assert report["summary"] == {
        "missing_cells": 5,
        "total_cells": 18,
        "columns_with_missing": 3,
        "all_blank_columns": 1,
        "constant_columns": 1,
        "non_finite_cells": 3,
    }
    assert columns["device"]["constant_nonblank"]
    assert not columns["empty"]["constant_nonblank"]
    assert not columns["c"]["constant_nonblank"]  # 2 and 2.0 are distinct CSV strings.
    assert columns["mixed"]["type"] == "text"
    assert columns["mixed"]["non_finite_count"] == 1 and columns["mixed"]["finite_min"] is None
    assert columns["b"]["non_finite_count"] == 2
    assert columns["b"]["finite_min"] == columns["b"]["finite_max"] == 5.0


def test_histogram_uses_real_counts_and_includes_final_edge(client, tmp_path):
    path = tmp_path / "values.csv"
    path.write_text(
        "value,label,constant,absent\n0,a,7,NaN\n1,b,7,inf\n2,c,7,\n2,d,7,\n ,e,7,\nNaN,f,7,\n",
        encoding="utf-8",
    )
    version = client.ingest_csv(path, "values")["id"]
    assert client.dataset_histogram(version, "value", 2) == {
        "column": "value",
        "edges": [0.0, 1.0, 2.0],
        "counts": [1, 3],
        "finite": 4,
        "missing": 1,
        "non_finite": 1,
    }
    assert client.dataset_histogram(version, "constant")["counts"] == [6]
    assert client.dataset_histogram(version, "absent")["edges"] == []
    for col, bins in (("unknown", 10), ("label", 10), ("value", 1), ("value", 65)):
        with pytest.raises(WorkspaceAPIError) as exc:
            client.dataset_histogram(version, col, bins)
        assert exc.value.status_code == 422


def test_histogram_extreme_and_adjacent_values_keep_valid_bin_edges(client, tmp_path):
    path = tmp_path / "limits.csv"
    path.write_text(
        "wide,narrow\n-1.79e308,1\n0,1.0000000000000002\n1.79e308,1\n", encoding="utf-8"
    )
    version = client.ingest_csv(path, "limits")["id"]
    wide = client.dataset_histogram(version, "wide", 2)
    assert wide["edges"] == [-1.79e308, 0, 1.79e308] and wide["counts"] == [1, 2]
    narrow = client.dataset_histogram(version, "narrow", 64)
    assert narrow["edges"] == [1.0, 1.0000000000000002] and narrow["counts"] == [3]


def test_detail_preserves_partial_evidence_lineage_and_raw_scores(client, tmp_path):
    data = snapshot(client, tmp_path)
    run = client.create_run(data["id"])
    run_id = run["id"]
    raw = client.run_detail(run_id)
    assert raw["manifest"] is None and raw["split_counts"] is None
    assert "manifest.json" in raw["evidence_issue"]
    manifest = {
        "dataset_version_id": data["id"],
        "dataset_digest": data["digest"],
        "features": ["a"],
        "target": "b",
        "seed": 12,
        "evaluation": {"split": "validation", "labels": [0, 1], "f1_average": "macro"},
        "classifier": "Tree",
        "parameters": {"max_depth": 3},
        "preprocessing": "passthrough",
        "preprocessing_parameters": {},
        "python": "3.12",
        "platform": "test",
        "packages": {"test": "1"},
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf8")
    client.log_artifact(run_id, path)
    response = client.http.get(f"/api/v1/runs/{run_id}/artifacts/manifest.json")
    assert response.headers["content-disposition"] == 'attachment; filename="manifest.json"'
    partial = client.run_detail(run_id)
    assert partial["manifest"] == manifest and "split.json" in partial["evidence_issue"]
    split = {
        "dataset_digest": data["digest"],
        "index_base": 0,
        "train": [0],
        "validation": [1],
        "test": [2],
    }
    path = tmp_path / "split.json"
    path.write_text(json.dumps(split), encoding="utf8")
    uploaded = client.log_artifact(run_id, path)
    code = tmp_path / "train.py"
    code.write_text("# Example\n", encoding="utf8")
    client.log_artifact(run_id, code)
    client.log_values(run_id, metrics={"validation_accuracy": 1.0, "validation_f1_macro": 1.0})
    client.finish_run(run_id)
    child = client.create_run(data["id"], parent_run_id=run_id)
    detail = client.run_detail(run_id)
    assert detail["evidence_issue"] is None
    assert detail["child_count"] == 1 and detail["child_runs"][0]["id"] == child["id"]
    assert detail["split_counts"] == {"train": 1, "validation": 1, "test": 1}
    malformed = tmp_path / "manifest.json"
    malformed.write_text(json.dumps({**manifest, "parameters": {"nested": [float("nan")]}}))
    client.log_artifact(child["id"], malformed)
    assert "Non-finite" in client.run_detail(child["id"])["evidence_issue"]
    digest = uploaded["digest"]
    (tmp_path / "workspace" / "blobs" / digest[:2] / digest).write_bytes(b"broken")
    damaged = client.run_detail(run_id)
    assert damaged["manifest"] == manifest and damaged["split_counts"] is None
    assert "integrity" in damaged["evidence_issue"]
    assert damaged["metrics"] == detail["metrics"]
    with pytest.raises(WorkspaceAPIError) as exc:
        client.run_detail("missing")
    assert exc.value.status_code == 404


def test_run_messages_survive_failure_and_retries(client, tmp_path):
    from uuid import uuid4

    version = snapshot(client, tmp_path)["id"]
    token = str(uuid4())
    with pytest.raises(ValueError, match="Target column is missing"):
        with client.tracked_run(version, "failed-fit") as run_id:
            original = client.log_message(run_id, "Starting training.", event_id=token)
            assert client.log_message(run_id, "Starting training.", event_id=token) == original
            with pytest.raises(WorkspaceAPIError) as exc:
                client.log_message(run_id, "Different message.", event_id=token)
            assert exc.value.status_code == 409
            raise ValueError("Target column is missing")
    assert client.get_run(run_id)["status"] == "FAILED"
    assert client.log_message(run_id, "Starting training.", event_id=token) == original
    first = client.run_logs(run_id, limit=1)
    last = client.run_logs(run_id, after=first["next_after"], limit=1)
    assert first["has_more"] and not last["has_more"]
    error = last["items"][0]
    assert error["level"] == "ERROR" and error["message"] == "ValueError: Target column is missing"
    client.finish_run(run_id, "FAILED", error_message=error["message"])
    with pytest.raises(WorkspaceAPIError):
        client.finish_run(run_id, "FAILED", error_message="Different failure")
    assert len(client.run_logs(run_id)["items"]) == 2
    with pytest.raises(WorkspaceAPIError):
        client.log_message(run_id, "Late")
    with client.tracked_run(version, "successful") as second:
        assert client.run_logs(second)["items"] == []
        for msg in ("", "   ", "a\0b", "x" * 4097):
            with pytest.raises(WorkspaceAPIError):
                client.log_message(second, msg)
        with pytest.raises(WorkspaceAPIError):
            client.finish_run(second, "COMPLETED", error_message="contradiction")
    assert client.get_run(second)["status"] == "COMPLETED"


def test_failed_wine_fit_records_root_and_child_errors(client, tmp_path, monkeypatch):
    import runpy
    from pathlib import Path

    pytest.importorskip("sklearn")
    from sklearn.pipeline import Pipeline

    recipe = Path(__file__).resolve().parents[1] / "examples/classification/train.py"
    train = runpy.run_path(str(recipe))["train"]
    train(client, tmp_path)
    parent = client.list_runs()["items"][0]
    original_fit = Pipeline.fit

    def fit_with_missing_label(pipeline, features, labels):
        return original_fit(pipeline, features, labels[:-1])

    monkeypatch.setattr(Pipeline, "fit", fit_with_missing_label)
    with pytest.raises(ValueError):
        client.rerun(parent["id"])
    with pytest.raises(ValueError):
        train(client, tmp_path)

    failed = client.list_runs(status="FAILED")["items"]
    assert len(failed) == 2
    assert {run["parent_run_id"] for run in failed} == {parent["id"], None}
    for run in failed:
        messages = client.run_logs(run["id"])["items"]
        assert [event["level"] for event in messages] == ["INFO", "ERROR"]
        assert messages[-1]["message"].startswith("ValueError:")


def test_profile_extrema_avoid_per_cell_builtin_reductions(tmp_path):
    import builtins
    import math
    import sys

    from ml_workspace.profile import profile_csv

    path = tmp_path / "exact.csv"
    path.write_bytes(
        "\ufeffnumber,mixed,constant,spelling\r\n"
        '-0,text,"two\nlines",2\r\n'
        '0,+Inf,"two\nlines",2.0\r\n'
        'NaN,5,"two\nlines",\u2003\r\n'.encode()
    )
    reductions = []

    def observe(frame, event, argument):
        if (
            event == "c_call"
            and argument in (builtins.min, builtins.max)
            and frame.f_code.co_name == "observe"
        ):
            reductions.append(argument)

    previous = sys.getprofile()
    sys.setprofile(observe)
    try:
        columns = profile_csv(path)["columns"]
    finally:
        sys.setprofile(previous)
    assert columns["number"]["non_finite_count"] == 1
    assert math.copysign(1, columns["number"]["finite_min"]) == -1
    assert math.copysign(1, columns["number"]["finite_max"]) == -1
    assert columns["mixed"]["type"] == "text"
    assert columns["mixed"]["non_finite_count"] == 1
    assert columns["mixed"]["finite_min"] is None
    assert columns["constant"]["constant_nonblank"]
    assert not columns["spelling"]["constant_nonblank"]
    assert columns["spelling"]["missing"] == 1
    assert not reductions


@pytest.mark.parametrize("target", ["runs", "experiments"])
def test_catalog_and_deep_explorer_bound_page_work(client, tmp_path, monkeypatch, target):
    from contextlib import contextmanager

    from ml_workspace.database import Database

    version = snapshot(client, tmp_path)
    template = client.create_run(version["id"], "fixture")
    db = Database(Workspace.open(tmp_path / "workspace"))
    size = 3000
    with db.connect() as conn:
        conn.executemany(
            "INSERT INTO experiments VALUES (?, ?)",
            [(f"exp-{i:05d}", f"experiment-{i:05d}") for i in range(size)],
        )
        conn.executemany(
            """INSERT INTO runs (id, experiment_id, dataset_version_id, status, started_at)
            VALUES (?, ?, ?, 'COMPLETED', ?)""",
            [
                (f"run-{i:05d}", f"exp-{i:05d}", version["id"], template["started_at"])
                for i in range(size)
            ],
        )

    counts = {"instructions": 0}
    statements = []
    connect = Database.connect

    def progress():
        counts["instructions"] += 100
        return 0

    @contextmanager
    def traced(database, **kwargs):
        with connect(database, **kwargs) as conn:
            conn.set_progress_handler(progress, 100)
            conn.set_trace_callback(statements.append)
            yield conn

    monkeypatch.setattr(Database, "connect", traced)
    if target == "runs":
        page = client.list_runs(offset=size - 50, limit=50)
        assert page["total"] == size + 1
        assert [row["id"] for row in page["items"]] == [f"run-{i:05d}" for i in reversed(range(50))]
        assert counts["instructions"] < 225_000
        # At this position, the page excludes just one run from the opposite end.
        assert any("LIMIT 50 OFFSET 1" in statement for statement in statements)
    else:
        page = client.list_experiments(limit=50)
        assert page["total"] == size + 1
        assert all(row["run_count"] == 1 for row in page["items"])
        assert counts["instructions"] < 120_000


def test_count_and_page_share_snapshot_during_concurrent_insert(client, tmp_path, monkeypatch):
    import threading
    from contextlib import contextmanager

    from ml_workspace.database import Database

    version = snapshot(client, tmp_path)
    original = client.create_run(version["id"], "writer")
    database = Database(Workspace.open(tmp_path / "workspace"))
    staged = threading.Event()
    after_count = threading.Event()
    connect = Database.connect

    def insert():
        assert after_count.wait(3)
        with connect(database) as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """INSERT INTO runs (id, experiment_id, dataset_version_id, status, started_at)
                VALUES ('parallel', ?, ?, 'RUNNING', ?)""",
                (original["experiment_id"], version["id"], original["started_at"]),
            )
            staged.set()

    def trace(statement):
        if "ORDER BY" in statement and "LIMIT" in statement and not after_count.is_set():
            after_count.set()
            assert staged.wait(3)

    @contextmanager
    def traced(db, **kwargs):
        with connect(db, **kwargs) as conn:
            conn.set_trace_callback(trace)
            yield conn

    worker = threading.Thread(target=insert)
    monkeypatch.setattr(Database, "connect", traced)
    worker.start()
    try:
        page = client.list_runs()
        assert staged.is_set()
        assert page["total"] == 1
        assert [row["id"] for row in page["items"]] == [original["id"]]
    finally:
        worker.join(5)
    assert not worker.is_alive()
    assert client.list_runs()["total"] == 2


def test_compact_detail_and_registered_artifact_pages(client, tmp_path, monkeypatch):
    """The legacy contracts still return the full list."""
    version = snapshot(client, tmp_path)
    run = client.create_run(version["id"], "artifact paging")
    path = f"/api/v1/runs/{run['id']}"
    small = tmp_path / "content.txt"
    small.write_bytes(b"saved evidence")
    client.http.post(
        path + "/artifacts", data={"name": "model.pkl"}, files={"file": small.read_bytes()}
    ).raise_for_status()
    from ml_workspace.database import Database

    with Database(Workspace.open(tmp_path / "workspace")).connect() as db:
        digest = db.execute("SELECT digest FROM artifacts WHERE run_id=?", (run["id"],)).fetchone()[
            0
        ]
        db.executemany(
            "INSERT INTO artifacts VALUES (?, ?, ?)",
            ((run["id"], f"extra-{index:05}.txt", digest) for index in range(10000)),
        )

    import sqlite3
    from contextlib import contextmanager

    artifact_reads = []
    original_connect = Database.connect

    @contextmanager
    def counted_connect(database, **kwargs):
        with original_connect(database, **kwargs) as connection:

            def row_factory(cursor, row):
                if tuple(field[0] for field in cursor.description) == (
                    "name",
                    "digest",
                    "size_bytes",
                ):
                    artifact_reads.append(row[0])
                return sqlite3.Row(cursor, row)

            connection.row_factory = row_factory
            yield connection

    monkeypatch.setattr(Database, "connect", counted_connect)
    response = client.http.get(path + "/detail?artifact_view=compact")
    response.raise_for_status()
    detail = response.json()
    assert detail["artifact_count"] == 10001
    assert len(response.content) <= 32 * 1024
    assert "artifacts" not in detail
    assert set(detail["artifact_references"]) == {"model.pkl"}
    assert artifact_reads == ["model.pkl"]
    assert all(
        len(client.http.get(path + suffix).json()["artifacts"]) == 10001
        for suffix in ("", "/detail")
    )
    page = client.http.get(path + "/artifacts").json()
    assert (page["offset"], page["limit"], page["total"]) == (0, 50, 10001)
    assert [row["name"] for row in page["items"]] == [f"extra-{i:05}.txt" for i in range(50)]
    last = client.http.get(path + "/artifacts?offset=10000&limit=100").json()
    assert [row["name"] for row in last["items"]] == ["model.pkl"]
    assert client.http.get(path + "/artifacts?limit=101").status_code == 422
    assert client.http.get(path + "/artifacts?offset=-1").status_code == 422
    assert client.http.get(path + "/detail?artifact_view=arbitrary").status_code == 422
    legacy_bytes = len(client.http.get(path + "/detail").content)
    print(f"Compact artifact fixture: {len(response.content)} bytes; legacy: {legacy_bytes} bytes")
    assert client.http.get("/api/v1/runs/unknown/artifacts").status_code == 404
    assert client.http.get(path + "/artifacts/model.pkl").content == small.read_bytes()


def test_artifact_pages_use_one_snapshot_with_concurrent_registration(
    client, tmp_path, monkeypatch
):
    version = snapshot(client, tmp_path)
    run = client.create_run(version["id"], "artifact snapshot")
    path = f"/api/v1/runs/{run['id']}/artifacts"
    existing = (
        client.http.post(path, data={"name": "b.txt"}, files={"file": ("b.txt", b"reference")})
        .raise_for_status()
        .json()
    )

    from concurrent.futures import ThreadPoolExecutor
    from contextlib import contextmanager
    from threading import Event

    from ml_workspace.database import Database

    original_connect = Database.connect
    database = Database(Workspace.open(tmp_path / "workspace"))
    count_started = Event()
    write_staged = Event()

    def concurrent_registration():
        assert count_started.wait(5)
        with original_connect(database) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO artifacts VALUES (?, ?, ?)",
                (run["id"], "a.txt", existing["digest"]),
            )
            write_staged.set()

    @contextmanager
    def intercept_count(database, **kwargs):
        with original_connect(database, **kwargs) as connection:

            def before_step(sql):
                if "SELECT count(*) FROM artifacts" in sql:
                    count_started.set()
                    write_staged.wait(5)

            if kwargs.get("read_only"):
                connection.set_trace_callback(before_step)
            yield connection

    monkeypatch.setattr(Database, "connect", intercept_count)
    with ThreadPoolExecutor(max_workers=1) as writer:
        pending = writer.submit(concurrent_registration)
        first = client.http.get(path).raise_for_status().json()
        pending.result(timeout=8)
    current = client.http.get(path).raise_for_status().json()
    assert first["total"] == 1
    assert [item["name"] for item in first["items"]] == ["b.txt"]
    assert current["total"] == 2
    assert [item["name"] for item in current["items"]] == ["a.txt", "b.txt"]
    other = client.create_run(version["id"], "unrelated")
    other_path = f"/api/v1/runs/{other['id']}/artifacts"
    assert client.http.get(other_path).json()["total"] == 0
    assert client.http.get(other_path + "/a.txt").status_code == 404


def test_failed_detail_returns_latest_recorded_error(client, tmp_path):
    version = snapshot(client, tmp_path)["id"]
    run = client.create_run(version, "failed-summary")["id"]
    client.log_message(run, "First diagnostic", level="ERROR")
    client.log_message(run, "Still working")
    client.finish_run(run, "FAILED", error_message="Final diagnostic")
    result = client.http.get(f"/api/v1/runs/{run}/detail?artifact_view=compact").json()
    assert result["failure_log"]["message"] == "Final diagnostic"


def test_constant_prefix_converts_once_and_preserves_counts(tmp_path, monkeypatch):
    from ml_workspace import profile

    conversions = []

    def convert(value):
        conversions.append(value)
        return float(value)

    monkeypatch.setattr(profile, "float", convert, raising=False)
    path = tmp_path / "prefix.csv"
    path.write_bytes(b"a,b,c,d\nNaN,-0,word,Inf\n ,,,\nNaN,-0,word,Inf\n1,0,NaN,Inf\n")
    report = profile.profile_csv(path)
    columns = report["columns"]
    assert list(columns) == ["a", "b", "c", "d"]
    assert report["summary"]["missing_cells"] == 4
    assert [v["non_finite_count"] for v in columns.values()] == [2, 0, 1, 3]
    assert columns["a"]["finite_min"] == 1
    assert str(columns["b"]["finite_max"]) == "-0.0"
    assert columns["c"]["type"] == "text"
    assert columns["d"]["constant_nonblank"]
    assert conversions == ["NaN", "-0", "word", "Inf", "1", "0", "NaN"]


def test_repeated_rows_preserve_counts_and_late_type_changes(tmp_path):
    from ml_workspace.profile import profile_csv

    path = tmp_path / "repeated.csv"
    pair = "A,-0,,1\nB,0, ,2\n"
    path.write_bytes(
        (
            "group,zero,missing,mixed\n"
            + pair * 50
            + "A,0,x,NaN\n"
            + pair * 50
            + "B,-0,x,text\nA,0,x,NaN\n"
        ).encode()
    )
    report = profile_csv(path)
    assert report["rows"] == 203
    columns = report["columns"]
    assert list(columns) == ["group", "zero", "missing", "mixed"]
    assert columns["missing"]["missing"] == 200
    assert columns["missing"]["constant_nonblank"]
    assert report["summary"]["non_finite_cells"] == 2
    assert columns["mixed"]["type"] == "text"
    assert columns["mixed"]["finite_min"] is columns["mixed"]["finite_max"] is None
    assert str(columns["zero"]["finite_min"]) == str(columns["zero"]["finite_max"]) == "-0.0"
    with path.open("ab") as file:
        file.write(b"A,-0,,1,extra\n")
    with pytest.raises(ValueError):
        profile_csv(path)
