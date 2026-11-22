"""Exercise the measurement workflow without a listening socket."""

import json
import runpy
from argparse import Namespace
from contextlib import contextmanager

import httpx
import pytest
from fastapi.testclient import TestClient


def test_measurement_outputs_and_cleanup(tmp_path, monkeypatch):
    Pipeline = pytest.importorskip("sklearn.pipeline").Pipeline
    DecisionTreeClassifier = pytest.importorskip("sklearn.tree").DecisionTreeClassifier
    script = runpy.run_path("scripts/measure_overhead.py")
    monkeypatch.chdir(tmp_path)
    roots = []

    @contextmanager
    def server(root, names):
        roots.append(root)
        apps = {name: script["workspace_app"](root, name) for name in names}

        @contextmanager
        def connect(name):
            with TestClient(apps[name]) as http:
                with script["Client"](transport=httpx.MockTransport(http.send)) as client:
                    yield client

        yield connect

    def register(client, folder):
        path = folder / "wine.csv"
        path.write_text("a,b\n1,0\n2,1\n", encoding="utf-8")
        return client.ingest_csv(path, "tiny")

    def train(client, folder):
        dataset = register(client, folder)
        assert client.dataset_bytes(dataset["id"]).startswith(b"a,b")
        with client.tracked_run(dataset["id"], "tiny"):
            Pipeline([("model", DecisionTreeClassifier(random_state=42))]).fit([[1], [2]], [0, 1])

    options = Namespace(
        repeats=2,
        seed=42,
        dedup_counts=[1, 2],
        integrity_counts=[1, 2],
        integrity_repeats=2,
        large_files=2,
        large_bytes=4096,
        output_dir="reports",
        notes="tiny smoke test",
        forest_pairs=2,
        forest_rows=32,
        forest_trees=2,
        fsync_check=False,
    )
    script["measure"](options, train, register, server)
    result = json.loads((tmp_path / "reports/results.json").read_text(encoding="utf-8"))
    report = (tmp_path / "reports/results.md").read_text(encoding="utf-8")
    assert result["config"]["notes"] == "tiny smoke test"
    assert {"os", "cpu", "ram_bytes", "power", "python", "packages", "git_commit", "git_clean"} <= (
        result["environment"].keys()
    )
    pairs = result["tracking"]["pairs"]
    assert len(pairs) == 2
    assert pairs[0]["order"] == pairs[1]["order"][::-1]
    assert {"total_ms", "training_only_ms"} <= pairs[0]["difference"].keys()
    assert result["deduplication"][1]["physical_blob_count"] == 1
    assert result["deduplication"][1]["sqlite_bytes"] > 0
    assert result["integrity"][-1]["blob_bytes"] == 8192
    assert result["integrity"][-1]["first_scan_ms"] > 0
    assert len(result["integrity"][-1]["later_scans_ms"]) == 1
    assert "Fit only" in report
    assert "First scan (ms)" in report
    assert roots and all(not root.exists() for root in roots)

    tracked = pairs[0]["tracked"]["http"]
    assert tracked["request_count"] == 4
    assert tracked["uploaded_bytes"] > 0
    assert [req["class"] for req in tracked["requests"]] == [
        "dataset_transfer",
        "dataset_transfer",
        "run_creation",
        "finish",
    ]
    assert result["tracking"]["order_effect_ms"]["tracked_first"]["total_ms"]["n"] == 1
    assert len(result["forest_tracking"]["pairs"]) == 2
