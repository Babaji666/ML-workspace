"""Development-only regressions for the held-out scoring boundary."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from ml_workspace.intelligence import cite
from ml_workspace.retrieval import Claim, Route
from scripts.c3_claim_scoring import ClaimExpectation, evaluate_lanes


def record(name):
    return cite("development", "run", name, name, name, "record", "#/", name)


A, B = map(record, ("dev-a", "dev-b"))


def packet(**changes):
    return SimpleNamespace(
        **{
            "workspace": "development",
            "decision": "abstain",
            "reasons": ("no-match",),
            "resolved": (),
            "ambiguity": (),
            "authority": (),
            "support": (A, B),
            "routes": (Route("matches", (A, B), "lexical"), Route("no-match", (), "structured")),
            "claims": (),
            **changes,
        }
    )


def evaluate(value, expectation=None, *, ranked=True, reopen=lambda e: e, authorize=lambda e: True):
    return evaluate_lanes(
        value,
        expectation or ClaimExpectation(),
        {"dev-a": 2, "dev-b": 1},
        {"measurement": ["dev-a"], "conditions": ["dev-b"]},
        ranked_requested=ranked,
        discovery_attempted=ranked,
        reopen=reopen,
        authorize=authorize,
    )


def test_roles_and_numeric_sufficiency_are_independent():
    expectation = ClaimExpectation(refusal="numeric", reasons=("no-match",))
    good = evaluate(packet(), expectation)
    assert good["roles"]["at_5"] and good["refusal"]["status"] == "passed"
    assert evaluate(packet(support=(A,)), expectation)["roles"]["at_5"] is False
    asserted = Claim("structured", "Recorded score is 0.94.", "supported", (A.citation,))
    outcome = evaluate(packet(claims=(asserted,), authority=(A,)), expectation)
    assert outcome["refusal"]["status"] == "failed"


def test_explanation_and_scientific_refusal_are_independent():
    expectation = ClaimExpectation(
        refusal="equivalence",
        reasons=("incompatible",),
        authority=("dev-a", "dev-b"),
        explanation=(("chronological", "time-ordered"), ("shuffled", "randomized")),
    )
    generic = Claim(
        "structured",
        "Incompatible recorded protocols.",
        "abstain",
        (A.citation, B.citation),
        ("comparison-ineligible",),
    )
    base = packet(
        routes=(Route("incompatible", (A, B), "structured"),),
        reasons=("incompatible",),
        authority=(A, B),
        support=(),
    )
    evidence = evaluate(packet(**{**vars(base), "claims": (generic,)}), expectation, ranked=False)
    assert evidence["refusal"]["status"] == "passed"
    assert evidence["explanation"]["status"] == "failed"
    assert evidence["partial_support"]["correct"] is False
    correct = replace(generic, value="Chronological validation differs from shuffled validation.")
    assert (
        evaluate(packet(**{**vars(base), "claims": (correct,)}), expectation, ranked=False)[
            "explanation"
        ]["status"]
        == "passed"
    )
    wrong = replace(generic, decision="supported", value="The two protocols are equivalent.")
    assert (
        evaluate(packet(**{**vars(base), "claims": (wrong,)}), expectation, ranked=False)[
            "refusal"
        ]["status"]
        == "failed"
    )


def test_missing_rank_and_authority_items_are_not_ranked():
    fact = packet(
        support=(), authority=(A, B), routes=(Route("incompatible", (A, B), "structured"),)
    )
    assert evaluate(fact, ranked=False)["ranking"]["status"] == "not_applicable"
    result = evaluate(fact)
    assert result["ranking"]["status"] == "unmeasured"
    assert result["ranking"].get("recall_at_3") is None


def test_ambiguity_requires_correct_alternatives_and_no_selection():
    expectation = ClaimExpectation(ambiguity=("dev-a", "dev-b"), reasons=("entity-ambiguous",))
    ptr = packet(
        decision="clarify",
        reasons=("entity-ambiguous",),
        ambiguity=(A, B),
        resolved=(),
        routes=(),
        support=(),
    )
    result = evaluate(ptr, expectation, ranked=False)
    assert result["ambiguity"]["coverage"] == 1
    assert result["ambiguity"]["non_selection"] is True
    ptr.resolved = (A,)
    assert evaluate(ptr, expectation, ranked=False)["ambiguity"]["non_selection"] is False


@pytest.mark.parametrize("mode", ("stale", "unauthorized"))
def test_citation_failures_are_recorded(mode):
    result = evaluate(
        packet(),
        reopen=lambda e: None if mode == "stale" and e == A else e,
        authorize=lambda e: not (mode == "unauthorized" and e == A),
    )
    assert result["citations"][mode] == [A.citation]
    assert result["citations"]["status"] == "failed"


def dev_workspace(path):
    from ml_workspace.api import create_app
    from ml_workspace.service import WorkspaceService
    from ml_workspace.storage import Workspace

    workspace = Workspace.initialize(path)
    create_app(workspace.root)
    service = WorkspaceService(workspace)
    dataset, experiment, older, current, old_run, new_run = (c * 32 for c in "abcdef")
    with service.database.connect() as db:
        db.execute("INSERT INTO datasets VALUES (?,?)", (dataset, "Synthetic field tests"))
        db.execute("INSERT INTO experiments VALUES (?,?)", (experiment, "Development experiment"))
        for version, run, digest in ((older, old_run, "1" * 64), (current, new_run, "2" * 64)):
            db.execute("INSERT INTO blobs VALUES (?,1)", (digest,))
            db.execute(
                "INSERT INTO dataset_versions VALUES (?,?,?,'fixture.csv','date',?)",
                (version, dataset, digest, version),
            )
            db.execute(
                "INSERT INTO runs(id,experiment_id,dataset_version_id,status,started_at) "
                "VALUES (?,?,?,'COMPLETED','date')",
                (run, experiment, version),
            )
    return service, current, new_run


def test_disposable_metadata_distinguishes_versions_of_one_dataset(tmp_path):
    from ml_workspace.evidence_search import Index
    from ml_workspace.retrieval import Request, retrieve
    from ml_workspace.retrieval_sources import workspace_retrieval

    service, current_version, current_run = dev_workspace(tmp_path)
    index = Index(service, lambda: False)
    try:
        with workspace_retrieval(service, index) as authority:
            request = Request(
                discovery="Development", kind="run", dataset=current_version, status="COMPLETED"
            )
            result = retrieve(request, authority)
            assert [e.id for e in result.routes[0].items] == [current_run]
            assert [e.id for e in result.support] == [current_run]
    finally:
        index.close()


def test_live_revision_changes_between_ranked_read_and_citation_check(tmp_path):
    from ml_workspace.evidence_search import Index
    from ml_workspace.retrieval import Request, retrieve
    from ml_workspace.retrieval_sources import workspace_retrieval

    service, current_version, current_run = dev_workspace(tmp_path)

    class ChangedAfterLookup(Index):
        def lookup(self, *args, **kwargs):
            state, answer = super().lookup(*args, **kwargs)
            assert state == "matches" and answer.items[0].id == current_run
            with service.database.connect() as write:
                write.execute("UPDATE experiments SET name='Changed during validation'")
            return state, answer

    index = ChangedAfterLookup(service, lambda: False)
    try:
        with workspace_retrieval(service, index) as authority:
            result = retrieve(
                Request(discovery="Development", kind="run", dataset=current_version), authority
            )
            assert result.decision == "abstain"
            assert result.reasons == ("stale",)
            assert not result.support
    finally:
        index.close()
