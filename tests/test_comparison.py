"""A shared metric name alone cannot establish that a score delta is meaningful."""

import json
from copy import deepcopy
from unittest.mock import Mock

import pytest

from ml_workspace.comparison import compare
from ml_workspace.errors import InvalidInput
from ml_workspace.reproduce import rerun


@pytest.fixture
def records():
    run = {
        "id": "left",
        "status": "COMPLETED",
        "dataset_version_id": "v",
        "dataset_version": {"digest": "data"},
        "metrics": {"validation_accuracy": 1, "validation_f1_macro": 1},
        "artifacts": [
            {"name": name, "digest": "source", "size_bytes": 600}
            for name in ("manifest.json", "split.json", "train.py")
        ],
    }
    files = {
        "manifest.json": {
            "dataset_version_id": "v",
            "dataset_digest": "data",
            "features": ["x"],
            "target": "cultivar",
            "seed": 42,
            "evaluation": {"split": "validation", "labels": [0, 1], "f1_average": "macro"},
            "classifier": "tree",
            "parameters": {},
            "preprocessing": "passthrough",
            "preprocessing_parameters": {},
            "python": "0.0",
            "platform": "test",
            "packages": {"numpy": "1"},
        },
        "split.json": {
            "index_base": 0,
            "dataset_digest": "data",
            "train": [0],
            "validation": [1],
            "test": [2],
        },
    }
    return run, {"left": files, "right": deepcopy(files)}


@pytest.mark.parametrize(
    ("filename", "change", "reason"),
    [
        ("split.json", {"validation": [2], "test": [1]}, "validation_rows"),
        ("split.json", {"validation": [0]}, "partition"),
        ("manifest.json", {"dataset_digest": "other"}, "identity"),
        ("manifest.json", {"target": "other"}, "target"),
        ("manifest.json", {"evaluation": {"split": "test"}}, "unsupported"),
    ],
)
def test_incompatible_context_suppresses_deltas(records, filename, change, reason):
    run, files = records
    files["right"][filename].update(change)
    report = compare(
        run, {**run, "id": "right"}, lambda run_id, name: json.dumps(files[run_id][name]).encode()
    )
    assert not report["comparable"]
    assert report["delta_right_minus_left"] == {}
    assert any(reason in text for text in report["reasons"])


def test_environment_mismatch_stops_before_creating_a_run(records):
    pytest.importorskip("sklearn")
    run, files = records
    client = Mock()
    client.get_run.return_value = run
    client.artifact_bytes.side_effect = lambda run_id, name: json.dumps(
        files[run_id][name]
    ).encode()
    with pytest.raises(InvalidInput, match="python differs"):
        rerun(client, "left")
    client.create_run.assert_not_called()
