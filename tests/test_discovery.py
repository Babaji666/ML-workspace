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
