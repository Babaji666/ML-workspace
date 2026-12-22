import copy
from uuid import uuid4

import pytest
from sklearn.datasets import load_diabetes
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

from ml_workspace.errors import InvalidInput
from ml_workspace.studio_recipes import StudioConfig, read_inputs
from ml_workspace.studio_runs import validate_evidence
from ml_workspace.studio_training import fit


def config(alpha=1):
    return StudioConfig(
        operation_id=uuid4(),
        experiment="R",
        dataset_version_id="v",
        recipe="ridge",
        features=["x"],
        target="y",
        parameters={"alpha": alpha},
        seed=42,
    ).resolved()


def csv_data(x, y):
    return ("x,y\n" + "".join(f"{a},{b}\n" for a, b in zip(x, y, strict=True))).encode()


def train(raw):
    doc, binary = fit(raw, config(), lambda _: None)
    assert binary
    validate_evidence(raw, config(), doc)
    return doc


def test_diabetes():
    x, y = load_diabetes(scaled=False, return_X_y=True)
    raw = csv_data(x[:, 2], y)
    doc = train(raw)
    split = doc["split"]
    assert [len(split[k]) for k in ("train", "validation", "test")] == [266, 88, 88]
    assert sorted(sum(split.values(), [])) == list(range(442))
    actual = y[split["validation"]]
    predicted = [row["predicted"] for row in doc["predictions"]]
    assert doc["metrics"] == pytest.approx(
        dict(
            validation_mae=mean_absolute_error(actual, predicted),
            validation_rmse=root_mean_squared_error(actual, predicted),
            validation_r2=r2_score(actual, predicted),
        )
    )
    assert doc["baseline"]["mean"] == pytest.approx(y[split["train"]].mean())
    for key, value in [
        ("index", False),
        ("observed", 99),
        ("residual", 0),
        ("predicted", float("nan")),
    ]:
        bad = copy.deepcopy(doc)
        bad["predictions"][0][key] = value
        with pytest.raises(InvalidInput):
            validate_evidence(raw, config(), bad)


def test_adverse_and_constant():
    x = list(range(40))
    split = train(csv_data(x, x))["split"]
    y = [-i if i in split["validation"] else i for i in x]
    doc = train(csv_data(x, y))
    assert doc["metrics"]["validation_r2"] < 0
    assert doc["metrics"]["validation_mae"] > doc["baseline"]["metrics"]["validation_mae"]
    for i in split["validation"]:
        y[i] = 4
    assert train(csv_data(x, y))["metrics"]["validation_r2"] is None


@pytest.mark.parametrize("target", ["", "inf", "nan", "class"])
def test_invalid_target(target):
    with pytest.raises(InvalidInput, match="target"):
        read_inputs(csv_data(range(20), [target] * 20), config())


def test_pair_and_inspection(tmp_path):
    import io
    from uuid import UUID

    from fastapi.testclient import TestClient

    from ml_workspace.api import create_app
    from ml_workspace.service import WorkspaceService
    from ml_workspace.storage import Workspace
    from ml_workspace.studio_runs import claim, publish

    workspace = Workspace.initialize(tmp_path / "workspace")
    service = WorkspaceService(workspace)
    service.database.migrate()
    raw = csv_data(range(40), range(40))
    v = service.ingest(io.BytesIO(raw), "test", "data.csv", str(uuid4()))

    def record(alpha, seed=42, damage=False):
        cfg = dict(config(alpha), dataset_version_id=v["id"], seed=seed)
        op = UUID(cfg["operation_id"])
        claim(service, op, cfg)
        doc, binary = fit(raw, cfg, lambda _: None)
        if damage:
            doc["baseline"]["mean"] += 1
        publish(service, op.hex, v["digest"], doc, binary)
        return op.hex

    with TestClient(create_app(workspace.root)) as client:
        a, b = record(1), record(20)

        def compare(left, right):
            return client.get("/api/v1/comparisons", params=dict(left=left, right=right)).json()

        report = compare(a, b)
        assert report["comparable"], report
        assert report["delta_right_minus_left"]["validation_mae"] > 0
        assert compare(b, a)["delta_right_minus_left"]["validation_mae"] < 0
        assert not compare(a, record(1, 43))["comparable"]
        assert not compare(a, record(1, damage=True))["comparable"]
        path = f"/api/v1/studio/jobs/{a}/evaluation"
        split = client.get(path).json()["split"]
        i = split["validation"][0]
        assert client.get(path, params=dict(row_index=i)).json()["inspection"] == dict(
            index=i, values=[i]
        )
        assert client.get(path, params=dict(row_index=split["test"][0])).status_code == 422


@pytest.mark.parametrize("alpha", [0, -1, float("inf"), float("nan"), 10**400])
def test_invalid_alpha(alpha):
    with pytest.raises(InvalidInput):
        config(alpha)


def test_training_only():
    x = list(range(40))
    first = train(csv_data(x, x))
    y = x.copy()
    for i in first["split"]["test"]:
        x[i] = y[i] = 1000000
    assert first == train(csv_data(x, y))
    for i in first["split"]["validation"]:
        y[i] += 1000
    assert [r["predicted"] for r in train(csv_data(x, y))["predictions"]] == [
        r["predicted"] for r in first["predictions"]
    ]
