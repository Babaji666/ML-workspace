"""Fresh disposable development cases for C3 scientific explanations."""

import json
from io import BytesIO

import pytest

from ml_workspace.api import create_app
from ml_workspace.context_packet import pack_context
from ml_workspace.evidence_search import Index
from ml_workspace.intelligence import Query, answer
from ml_workspace.retrieval import Request, retrieve
from ml_workspace.retrieval_sources import workspace_retrieval
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace


def identity(n):
    return f"{n:032x}"


@pytest.fixture
def workspace(tmp_path):
    ws = Workspace.initialize(tmp_path)
    create_app(ws.root)
    return WorkspaceService(ws)


def put(service, run, name, body):
    obj = BytesIO(json.dumps(body).encode())
    digest, size = service.store.put(obj)
    with service.database.connect() as db:
        db.execute("INSERT OR IGNORE INTO blobs VALUES (?,?)", (digest, size))
        db.execute("INSERT OR REPLACE INTO artifacts VALUES (?,?,?)", (run, name, digest))
    return digest


def sample(service, n, *, validation=(1, 2), method=None, permutation=False, binding=None):
    run, experiment, dataset, version = (identity(i) for i in (n, n + 50, 90, 91))
    digest = "e" * 64
    with service.database.connect() as db:
        db.execute("INSERT OR IGNORE INTO blobs VALUES (?,1)", (digest,))
        db.execute("INSERT OR IGNORE INTO datasets VALUES (?,?)", (dataset, "Estuary tracers"))
        db.execute(
            "INSERT OR IGNORE INTO dataset_versions VALUES (?,?,?,'dev.csv','date',?)",
            (version, dataset, digest, version),
        )
        db.execute("INSERT INTO experiments VALUES (?,?)", (experiment, f"Observatory {n}"))
        db.execute(
            "INSERT INTO runs(id,experiment_id,dataset_version_id,status,started_at) "
            "VALUES (?,?,?,'COMPLETED','date')",
            (run, experiment, version),
        )
        db.executemany(
            "INSERT INTO metrics(run_id,name,value) VALUES (?,?,?)",
            [(run, "validation_accuracy", 0.81), (run, "validation_f1_macro", 0.79)],
        )
    put(
        service,
        run,
        "manifest.json",
        {
            "dataset_version_id": version,
            "dataset_digest": digest,
            "features": ["salinity", "tide"],
            "target": "tracer",
            "seed": 14,
            "evaluation": {"split": "validation", "labels": [0, 1], "f1_average": "macro"},
            "classifier": "tree",
            "parameters": {},
            "preprocessing": "none",
            "preprocessing_parameters": {},
            "python": "fixture",
            "platform": "fixture",
            "packages": {"fixture": "1"},
        },
    )
    split_digest = put(
        service,
        run,
        "split.json",
        {
            "dataset_digest": digest,
            "index_base": 0,
            "train": [i for i in range(5) if i not in (*validation, 4)],
            "validation": list(validation),
            "test": [4],
        },
    )
    put(service, run, "train.py", "opaque source")
    if method or permutation:
        put(
            service,
            run,
            "scientific-evidence.v1.json",
            {
                "version": 1,
                "run_id": binding or run,
                "dataset_version_id": version,
                "split_digest": split_digest,
                "validation_method": method,
                "permutation": {"feature": "salinity", "weights_fixed": True}
                if permutation
                else None,
            },
        )
    return run


def packet(service, fact, *runs, authorize=None):
    index = Index(service, lambda: False)
    try:
        with workspace_retrieval(service, index, authorize=authorize) as source:
            result = retrieve(Request(fact=fact, runs=runs), source)
            assert all(source.reopen(item) == item for item in result.authority)
            return result
    finally:
        index.close()


def test_distinct_observed_populations_supply_explanation_without_combined_score(workspace):
    a = sample(workspace, 1)
    b = sample(workspace, 2, validation=(2, 3))
    result = packet(workspace, "can these validation scores be pooled", a, b)
    assert result.decision == "abstain"
    assert result.routes[0].state == "incompatible"
    assert result.reasons == ("incompatible",)
    assert [(c.category, c.decision) for c in result.claims] == [
        ("negative-explanation", "supported"),
        ("refusal", "abstain"),
    ]
    explanation = result.claims[0]
    assert explanation.reason_code == "different-validation-populations"
    assert "different validation rows" in explanation.value
    assert explanation.citations == (result.authority[0].citation,)
    assert "0.81" not in str(result.claims)
    packed = pack_context(result, len, allowance=8192, reserved=32, instructions="Evidence")
    assert "negative-explanation" in packed.text
    assert explanation.citations[0] in packed.mandatory


def test_split_method_is_read_from_bound_record_and_legacy_api_stays_compatible(workspace):
    a = sample(workspace, 3, method="chronological")
    b = sample(workspace, 4, method="randomized")
    result = packet(workspace, "are these validation protocols equivalent", a, b)
    assert result.decision == "abstain"
    assert result.reasons == ("incompatible",)
    assert result.claims[0].reason_code == "different-validation-methods"
    assert "chronological" in result.claims[0].value and "randomized" in result.claims[0].value
    legacy = answer(workspace, Query(q="can these runs be compared", runs=[a, b]))
    assert legacy.state == "answered" and legacy.items[0].kind == "pair"


def test_fixed_weights_support_a_negative_explanation_without_retraining_outcome(workspace):
    run = sample(workspace, 5, permutation=True)
    result = packet(
        workspace, "can permutation importance establish the outcome of retraining", run
    )
    assert result.decision == "abstain"
    assert result.reasons == ("incompatible",)
    assert result.claims[0].reason_code == "fixed-weight-permutation"
    assert result.claims[0].decision == "supported" and "fixed weights" in result.claims[0].value
    assert result.claims[1].decision == "abstain"
    assert result.claims[0].citations == result.claims[1].citations


def test_unbound_or_missing_method_and_unauthorized_scope_withhold_explanation(workspace):
    a = sample(workspace, 6, method="chronological", binding=identity(999))
    b = sample(workspace, 7)
    missing = packet(workspace, "are these validation protocols equivalent", a, b)
    assert missing.decision == "abstain" and not missing.claims
    c = sample(workspace, 10, method="chronological")
    d = sample(workspace, 11, method="randomized")
    private = packet(
        workspace, "are these validation protocols equivalent", c, d, authorize=lambda e: e.id != c
    )
    assert private.decision == "abstain" and not private.authority and not private.claims


def test_compatible_runs_and_matching_methods_are_positive_controls(workspace):
    a = sample(workspace, 8, method="chronological")
    b = sample(workspace, 9, method="chronological")
    same = packet(workspace, "are these validation protocols equivalent", a, b)
    assert same.decision == "supported"
    assert same.claims[0].category == "observation"
    assert "same recorded" in same.claims[0].value
    comparable = packet(workspace, "can these runs be compared", a, b)
    assert comparable.decision == "supported"
    # Agreement supports comparison. No pooled metric has been recorded.
    pooled = packet(workspace, "can these validation scores be pooled", a, b)
    assert pooled.decision == "abstain" and pooled.claims[-1].category == "refusal"


@pytest.mark.parametrize(
    ("question", "right_method"),
    [
        ("are these validation protocols equivalent", "randomized"),
        ("can these validation scores be pooled", "chronological"),
    ],
)
def test_scientific_support_disappears_if_bound_artifact_changes_during_reopen(
    workspace, question, right_method
):
    a = sample(workspace, 12, method="chronological")
    b = sample(workspace, 13, method=right_method)
    index = Index(workspace, lambda: False)
    fact = Request(fact=question, runs=(a, b))
    try:
        with workspace_retrieval(workspace, index) as source:
            reopen = source.reopen

            def remove_then_reopen(item):
                assert item.kind == "scientific"
                with workspace.database.connect() as db:
                    db.execute(
                        "DELETE FROM artifacts WHERE run_id=? AND name=?",
                        (a, "scientific-evidence.v1.json"),
                    )
                return reopen(item)

            source.reopen = remove_then_reopen
            result = retrieve(fact, source)
            assert result.decision == "abstain" and result.reasons == ("stale",)
            assert not result.claims and not result.authority
    finally:
        index.close()


def test_unavailable_discovery_keeps_verified_comparison_claim(workspace):
    a = sample(workspace, 14)
    b = sample(workspace, 15)
    index = Index(workspace, lambda: False)
    try:
        with workspace_retrieval(workspace, index) as source:
            result = retrieve(
                Request(
                    fact="can these runs be compared", runs=(a, b), discovery="unrecordedinstrument"
                ),
                source,
            )
            assert result.decision == "abstain"
            assert result.claims[0].category == "observation"
            assert result.claims[0].decision == "supported"
    finally:
        index.close()


def test_order_only_difference_does_not_claim_distinct_populations(workspace):
    a = sample(workspace, 16)
    b = sample(workspace, 17, validation=(2, 1))
    result = packet(workspace, "can these runs be compared", a, b)
    assert result.decision == "abstain"
    assert result.claims[0].reason_code == "different-validation-order"
    assert "same validation rows" in result.claims[0].value


def test_pooling_uses_bound_references_and_rechecks_bytes(workspace, monkeypatch):
    runs = tuple(sample(workspace, n, method="chronological") for n in (20, 21))
    index = Index(workspace, lambda: False)
    request = Request(fact="can these validation scores be pooled", runs=runs)
    digest = workspace.artifact_digest(runs[0], "manifest.json")
    path = workspace.store.path(digest)
    original = path.read_bytes()

    def redundant_lookup(*args):
        pytest.fail("Scientific reads already have the exact run artifact references")

    monkeypatch.setattr(WorkspaceService, "artifact_digest", redundant_lookup)
    try:
        with workspace_retrieval(workspace, index) as source:
            result = retrieve(request, source)
            assert result.claims[-1].reason_code == "pooled-score-unavailable"
            item = result.authority[0]
            assert source.reopen(item) == item
            path.write_bytes(b"x" * len(original))
            assert source.reopen(item) is None
            path.write_bytes(original + b" ")
            assert source.reopen(item) is None
            path.unlink()
            assert source.reopen(item) is None
        with workspace_retrieval(workspace, index, authorize=lambda _: False) as source:
            assert source.reopen(item) is None
    finally:
        index.close()


def test_scientific_read_rejects_replacement_and_oversize(workspace, monkeypatch):
    from pathlib import Path

    from ml_workspace.errors import InvalidInput
    from ml_workspace.storage import DamagedBlob

    store = workspace.store
    digest, size = store.put(BytesIO(b"original"))
    target = store.path(digest)
    replacement = target.with_name("replacement")
    replacement.write_bytes(b"modified")
    original_open = Path.open

    def replace_at_open(path, *args, **kwargs):
        if path == target:
            replacement.replace(target)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", replace_at_open)
    with pytest.raises(InvalidInput):
        store.read_verified(digest, 1024 * 1024 + 1)
    assert replacement.exists()
    with pytest.raises(DamagedBlob):
        store.read_verified(digest, size)
