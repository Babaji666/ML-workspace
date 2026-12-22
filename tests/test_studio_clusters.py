from uuid import uuid4

import pytest

from ml_workspace.errors import InvalidInput
from ml_workspace.studio_recipes import StudioConfig
from ml_workspace.studio_runs import validate_evidence
from ml_workspace.studio_training import fit


def config(**extra):
    return StudioConfig(
        operation_id=uuid4(),
        dataset_version_id="test",
        experiment="groups",
        recipe="kmeans",
        features=["x", "y"],
        seed=42,
        **extra,
    ).resolved()


def test_clusters():
    from ml_workspace.studio_clusters import ari

    raw = b"x,y,label\n" + b"0,2,a\n" * 10 + b"2,0,b\n" * 10
    c = config(parameters={"n_clusters": 2})
    doc, _ = fit(raw, c, lambda event: None)
    assert doc["metrics"] == {"inertia": 0, "silhouette": 1}
    assert doc["sizes"] == [10, 10]
    validate_evidence(raw, c, doc)
    assert ari(doc["assignments"], [1 - i for i in doc["assignments"]]) == 1
    doc["assignments"][0] ^= 1
    with pytest.raises(InvalidInput):
        validate_evidence(raw, c, doc)
    with pytest.raises(InvalidInput):
        fit(raw, config(), lambda event: None)
    with pytest.raises(InvalidInput):
        config(target="label")


@pytest.mark.parametrize("k", [0, 1, 2.5, 21])
def test_bounds(k):
    with pytest.raises(InvalidInput):
        config(parameters={"n_clusters": k})


def test_parity_and_silhouette_budget():
    from sklearn.metrics import adjusted_rand_score

    from ml_workspace.studio_clusters import ari, evaluator

    c = config()
    raw = b"x,y,label\n" + b"".join(f"{i % 10},1,ignore\n".encode() for i in range(1001))
    state = {}
    doc, _ = fit(raw, c, lambda event: None, export=state)
    assert doc["metrics"]["silhouette"] is None
    assert doc["split"] == {"fit": list(range(1001))}
    assert sum(doc["sizes"]) == 1001
    matrix = validate_evidence(raw, c, doc)
    predict = evaluator(state)
    assert [predict(v)["cluster"] for v in matrix] == doc["assignments"]
    other = [i % 4 for i in range(1001)]
    assert ari(other, doc["assignments"]) == pytest.approx(
        adjusted_rand_score(other, doc["assignments"])
    )
    with pytest.raises(InvalidInput):
        predict([float("inf"), 1])
    assert evaluator(dict(mean=[0], scale=[1], centers=[[-1], [1]]))([0])["cluster"] == 0
    for key in ["sizes", "centroids", "axes", "split", "iterations", "requested", "realized"]:
        with pytest.raises(InvalidInput):
            validate_evidence(raw, c, {**doc, key: None})


def test_verified_pair(tmp_path):
    import io
    from uuid import UUID

    from ml_workspace.service import WorkspaceService
    from ml_workspace.storage import Workspace
    from ml_workspace.studio_comparison import studio_pair
    from ml_workspace.studio_runs import claim, publish

    service = WorkspaceService(Workspace.initialize(tmp_path / "workspace"))
    service.database.migrate()
    raw = b"x,y,label\n" + b"".join(f"{i},{i % 3},unused\n".encode() for i in range(30))
    source = service.ingest(io.BytesIO(raw), "test", "data.csv", str(uuid4()))

    def run(seed, features):
        c = dict(config(), seed=seed, features=features, dataset_version_id=source["id"])
        operation = UUID(c["operation_id"])
        claim(service, operation, c)
        export = {}
        doc, model = fit(raw, c, lambda event: None, export=export)
        publish(service, operation.hex, source["digest"], doc, model, export=export)
        return service.run(operation.hex)

    a, b = run(0, ["x", "y"]), run(1, ["x", "y"])
    pair = studio_pair(service, a, b)[0]
    assert pair["comparable"] and "adjusted_rand_index" in pair
    assert (
        pair["delta_right_minus_left"]["inertia"]
        == b["metrics"]["inertia"] - a["metrics"]["inertia"]
    )
    assert not studio_pair(service, a, run(0, ["y", "x"]))[0]["comparable"]
    a["metrics"]["inertia"] += 1
    assert not studio_pair(service, a, b)[0]["comparable"]
