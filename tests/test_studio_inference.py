"""Qualification controls for numerical exports without reading estimator objects."""

import copy
import io
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.errors import InvalidInput
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace
from ml_workspace.studio_inference import NAME, classifier, ridge
from ml_workspace.studio_runs import claim, publish
from ml_workspace.studio_training import fit


def test_tree_precision_tie_and_structure():
    tree = {
        "nodes": [
            dict(feature=0, threshold=1.0, left=1, right=2),
            dict(p=[0.5, 0.5]),
            dict(p=[0.0, 1.0]),
        ]
    }
    predict = classifier(tree, 1, ["01", "é"], 1)
    assert predict([1 + 1e-9])["predicted_class"] == "01"
    assert predict([1 + 1e-6])["predicted_class"] == "é"
    with pytest.raises(InvalidInput):
        predict([1e60])
    for field, value in (
        ("left", 0),
        ("right", 1),
        ("left", True),
        ("threshold", float("nan")),
        ("feature", 1),
    ):
        bad = copy.deepcopy(tree)
        bad["nodes"][0][field] = value
        with pytest.raises(InvalidInput):
            classifier(bad, 1, ["a", "b"], 1)


def test_ridge_limits():
    state = dict(weights=[-2.0], mean=[1.0], scale=[2.0], intercept=-1.0)
    assert ridge(state, 1)([3.0])["predicted_value"] == -3
    for change in (
        dict(weights=[True]),
        dict(scale=[0.0]),
        dict(mean=[]),
        dict(intercept=float("inf")),
    ):
        with pytest.raises(InvalidInput):
            ridge({**state, **change}, 1)
    with pytest.raises(InvalidInput):
        ridge(dict(state, scale=[0.1]), 1)([1e308])


def test_ridge_identity_and_parity(tmp_path):
    ws = Workspace.initialize(tmp_path / "studio")
    service = WorkspaceService(ws)
    service.database.migrate()
    raw = ("z,x,y\n" + "".join(f"7,{i},{-3 * i + 1}\n" for i in range(40))).encode()
    version = service.ingest(io.BytesIO(raw), "example", "data.csv", str(uuid4()))

    def record(change=0):
        op = uuid4()
        cfg = dict(
            recipe="ridge",
            features=["x", "z"],
            seed=42,
            experiment="trial",
            parameters={"alpha": 1.0},
            target="y",
            dataset_version_id=version["id"],
            operation_id=str(op),
        )
        claim(service, op, cfg)
        state = {}
        doc, binary = fit(raw, cfg, lambda _: None, export=state)
        state["intercept"] += change
        publish(service, op.hex, version["digest"], doc, binary, export=state)
        return op.hex, doc

    run, doc = record()
    bad, _ = record(2)
    with TestClient(
        create_app(ws.root, local_port=8011), base_url="http://localhost:8011"
    ) as client:
        url = f"/api/v1/runs/{run}/playground"
        assert client.get(url.replace(run, bad)).status_code == 500
        meta = client.get(url).json()
        for row in doc["predictions"]:
            body = {
                "expected_model_digest": meta["model_digest"],
                "expected_evaluator_revision": meta["evaluator_revision"],
                "features": {"z": 7, "x": row["index"]},
            }
            resp = client.post(url + "/predict", json=body).json()
            assert resp["receipt"]["predicted_value"] == pytest.approx(
                row["predicted"], abs=1e-12, rel=1e-12
            )
            assert "probabilities" not in resp["receipt"] and not resp["persisted"]
        assert (
            client.post(
                url + "/predict", json=dict(body, expected_model_digest="a" * 64)
            ).status_code
            == 409
        )
        assert client.post(url + "/predict", json=dict(body, features={"x": 5})).status_code == 422
        for a in service.run(run)["artifacts"]:
            if a["name"] in (NAME, "model.pkl", "studio-evaluation.v1.json"):
                path = service.store.path(a["digest"])
                orig = path.read_bytes()
                path.write_bytes(orig[:-1] + bytes([orig[-1] ^ 1]))
                assert client.get(url).status_code == 500
                path.write_bytes(orig)
