"""Public model-free packet tests using fresh disposable evidence."""

import json
import runpy

import httpx
import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.comparison import compare
from ml_workspace.context_packet import pack_context
from ml_workspace.intelligence_packets import PacketRequest
from ml_workspace.retrieval_sources import workspace_retrieval
from ml_workspace.retrieval_trace import replay
from ml_workspace.sdk import Client
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace
from scripts.stage10d_capture import capture_case
from tests.test_c3_science import put, sample

BASE = "/api/v1/intelligence/"
POOL = "Can these validation scores be pooled?"


@pytest.fixture
def bench(tmp_path):
    space = Workspace.initialize(tmp_path)
    app = create_app(space.root)
    service = WorkspaceService(space)
    left = sample(service, 132, method="chronological")
    right = sample(service, 133, method="randomized")
    with TestClient(app) as client:
        yield client, app, service, left, right


def send(client, trace=False, **request):
    return client.post(BASE + "packet", json={"version": 1, "request": request, "trace": trace})


def test_stage10d_development_capture_reopens_authorized_scientific_evidence(bench):
    client, _, _, left, right = bench
    checked = set()

    def authorized(evidence):
        checked.add(evidence.citation)
        return True

    request = {"fact": POOL, "runs": [left, right]}
    result = capture_case(client, request, authorize=authorized)
    assert result["packet"]["decision"] == "abstain"
    assert result["citations"]["status"] == "passed"
    assert result["citations"]["count"] == len(checked) > 0
    denied = capture_case(client, request, authorize=lambda evidence: False)
    assert denied["citations"]["status"] == "failed"
    assert set(denied["citations"]["unauthorized"]) == checked


def test_stage10d_rejects_execution_modes_before_dispatch():
    with pytest.raises(ValueError, match="mode"):
        capture_case(None, {"mode": "semantic", "discovery": "sample"}, authorize=bool)


def test_stage10d_preserves_lexical_result_order(bench):
    client, _, _, left, _ = bench
    request = {"mode": "lexical", "discovery": "Observatory 132", "kind": "run"}
    baseline = send(client, **request).raise_for_status().json()["packet"]
    result = capture_case(client, request, authorize=bool)
    assert result["packet"]["routes"] == baseline["routes"]
    (route,) = result["packet"]["routes"]
    assert route["channel"] == "lexical"
    assert route["items"][0]["id"] == left
    assert result["citations"]["status"] == "passed"


def test_stage10d_marks_a_failed_reopen_without_suppressing_the_packet(bench, monkeypatch):
    client, _, _, left, right = bench
    lookups = []

    def unavailable(path):
        lookups.append(path)
        return httpx.Response(404)

    monkeypatch.setattr(client, "get", unavailable)
    result = capture_case(client, {"fact": POOL, "runs": [left, right]}, authorize=bool)
    assert result["packet"]["decision"] == "abstain"
    assert result["citations"]["status"] == "failed"
    assert len(result["citations"]["stale"]) == len(lookups) == len(set(lookups)) > 0


def test_stage10d_rejects_conflicting_payloads_for_one_citation(bench):
    client, _, _, left, right = bench
    original_post = client.post

    def conflicting_post(*args, **kwargs):
        response = original_post(*args, **kwargs)
        payload = response.json()
        record = payload["packet"]["authority"][0]
        payload["packet"]["authority"].insert(0, record | {"title": "Conflicting title"})
        return httpx.Response(200, json=payload, request=response.request)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(client, "post", conflicting_post)
        with pytest.raises(ValueError, match="Conflicting payloads"):
            capture_case(client, {"fact": POOL, "runs": [left, right]}, authorize=bool)


def test_compatible_wine_pooling_abstains_without_marking_evaluations_incompatible(tmp_path):
    workspace = Workspace.initialize(tmp_path / "workspace")
    train = runpy.run_path("examples/classification/train.py")["train"]
    with (
        TestClient(create_app(workspace.root)) as client,
        Client(transport=httpx.MockTransport(client.send)) as sdk,
    ):
        train(sdk, tmp_path)
        runs = [row["id"] for row in sdk.list_runs()["items"]]
        assert len(runs) == 2
        compare = send(client, fact="Can these runs be compared?", runs=runs).raise_for_status()
        assert compare.json()["packet"]["decision"] == "supported"
        response = send(client, mode="structured", fact=POOL, runs=runs).raise_for_status()
        (tmp_path / "pooling-packet.json").write_bytes(response.content)
        packet = response.json()["packet"]
        assert packet["decision"] == "abstain"
        assert [(c["reason_code"], c["decision"]) for c in packet["claims"]] == [
            ("compatible-recorded-evaluations", "supported"),
            ("pooled-score-unavailable", "abstain"),
        ]
        (source,) = packet["authority"]
        assert source["href"] == f"#/compare?left={runs[0]}&right={runs[1]}"
        assert client.get(BASE + "evidence/" + source["citation"]).json() == source
        assert packet["routes"][0]["state"] == "unavailable"
        assert packet["reasons"] == ["unavailable"]


def test_packet_preserves_factual_answer_and_rejects_execution_modes(bench):
    client, *_ = bench
    legacy = client.post(BASE + "query", json={"q": "how many datasets"}).json()
    result = send(client, mode="structured", fact="how many datasets").raise_for_status().json()
    assert result["packet"]["claims"][0]["value"] == legacy["message"]
    assert result["packet"]["authority"] == legacy["items"]
    assert result["trace"] is None
    for request in (
        {"mode": "semantic", "discovery": "local"},
        {"mode": "generated", "fact": "facts"},
        {"mode": "lexical", "discovery": "local", "generate": True},
    ):
        assert send(client, **request).status_code == 422


def test_science_claims_reopen_and_partial_support_survives_no_matches(bench):
    client, _, service, left, right = bench
    fact = "are these validation protocols equivalent"
    result = (
        send(client, fact=fact, runs=[left, right], discovery="notpresentanything")
        .raise_for_status()
        .json()
    )
    packet = result["packet"]
    assert packet["decision"] == "abstain"
    assert [c["decision"] for c in packet["claims"]] == ["supported", "abstain"]
    assert packet["claims"][0]["reason_code"] == "different-validation-methods"
    assert packet["routes"][1]["state"] == "no-match"
    citation = packet["authority"][0]["citation"]
    assert client.get(BASE + "evidence/" + citation).json() == packet["authority"][0]
    assert client.get(BASE + "evidence/" + ("0" * 64) + citation[64:]).status_code == 404
    with service.database.connect() as db:
        db.execute(
            "DELETE FROM artifacts WHERE run_id=? AND name=?", (left, "scientific-evidence.v1.json")
        )
    assert client.get(BASE + "evidence/" + citation).status_code == 409


def test_verified_protocol_difference_takes_precedence_over_comparable_report(bench):
    client, _, service, left, right = bench
    runs = [service.run(run) for run in (left, right)]
    assert compare(*runs, service.read_artifact)["comparable"]
    packet = send(client, fact=POOL, runs=[left, right]).raise_for_status().json()["packet"]
    assert packet["routes"][0]["state"] == "incompatible"
    assert packet["decision"] == "abstain"
    assert packet["reasons"] == ["incompatible"]
    assert [claim["reason_code"] for claim in packet["claims"]] == [
        "different-validation-methods",
        "pooled-score-unavailable",
    ]


@pytest.mark.parametrize("condition", ["missing", "invalid", "damaged"])
def test_unverified_pooling_evidence_does_not_establish_compatibility(bench, condition):
    client, _, service, left, right = bench
    if condition == "missing":
        with service.database.connect() as db:
            db.execute("DELETE FROM artifacts WHERE run_id=? AND name='manifest.json'", (left,))
    elif condition == "invalid":
        put(service, left, "manifest.json", {"invalid": True})
    else:
        artifact = next(a for a in service.run(left)["artifacts"] if a["name"] == "manifest.json")
        service.store.path(artifact["digest"]).write_bytes(b"damaged")
    packet = send(client, fact=POOL, runs=[left, right]).raise_for_status().json()["packet"]
    assert packet["decision"] == "abstain"
    assert packet["reasons"] == ["no-match"]
    assert not packet["claims"] and not packet["authority"]


def test_pooling_respects_scope_and_keeps_unrelated_requests_fail_closed(bench):
    client, app, _, left, right = bench
    for request, decision, reason in (
        ({"fact": POOL, "runs": [left]}, "clarify", "ambiguous"),
        ({"fact": POOL, "runs": [left, left]}, "clarify", "ambiguous"),
        ({"fact": POOL, "runs": [left, "0" * 32]}, "abstain", "no-match"),
        ({"fact": POOL, "runs": [left, right], "kind": "model"}, "clarify", "ambiguous"),
        ({"fact": "Can these scores be extrapolated?"}, "abstain", "unsupported"),
        (
            {"fact": "Can these scores be extrapolated?", "runs": [left, right]},
            "clarify",
            "ambiguous",
        ),
    ):
        packet = send(client, **request).raise_for_status().json()["packet"]
        assert (packet["decision"], packet["reasons"]) == (decision, [reason])
        assert not packet["claims"] and not packet["authority"]
    app.state.intelligence_authorize = lambda item: item.id != left
    packet = send(client, fact=POOL, runs=[left, right]).raise_for_status().json()["packet"]
    assert packet["reasons"] == ["unavailable"]
    assert not packet["claims"] and not packet["authority"]


def test_compatible_pooling_replays_and_packs_the_observation_and_refusal(bench):
    client, app, service, left, _ = bench
    right = sample(service, 134, method="chronological")
    for runs in ([left, right], [right, left]):
        request = {"fact": POOL, "runs": runs}
        result = send(client, trace=True, **request).raise_for_status().json()
        trace = result["trace"]
        receipt = json.loads(trace)
        index = app.state.intelligence
        with workspace_retrieval(index.service, index, durable_trace=True) as source:
            packet = replay(
                trace,
                PacketRequest(**request),
                source,
                build=receipt["build"],
                configuration=receipt["configuration"],
            )
        assert packet.reasons == ("unavailable",)
        (item,) = packet.authority
        assert item.href == f"#/compare?left={runs[0]}&right={runs[1]}"
        packed = pack_context(packet, len, allowance=8192, reserved=256, instructions="Evidence")
        context = json.loads(packed.text.split("\n\n", 1)[1])["context"]
        assert context["decision"] == "abstain"
        assert context["reasons"] == ["unavailable"]
        assert [(c["reason_code"], c["decision"], c["citations"]) for c in context["claims"]] == [
            ("compatible-recorded-evaluations", "supported", [item.citation]),
            ("pooled-score-unavailable", "abstain", [item.citation]),
        ]


def test_ambiguity_exact_selection_and_navigation(bench):
    client, _, service, left, right = bench
    with service.database.connect() as db:
        db.execute(
            "UPDATE experiments SET name=? WHERE id=(SELECT experiment_id FROM runs WHERE id=?)",
            ("Coastal panel", left),
        )
        db.execute(
            "UPDATE experiments SET name=? WHERE id=(SELECT experiment_id FROM runs WHERE id=?)",
            ("COASTAL PANEL", right),
        )
    result = (
        send(client, discovery="Coastal panel", entity={"kind": "run", "name": "Coastal panel"})
        .raise_for_status()
        .json()["packet"]
    )
    assert result["decision"] == "clarify" and not result["resolved"]
    assert {item["id"] for item in result["ambiguity"]} == {left, right}
    chosen = (
        send(client, discovery="Coastal panel", entity={"kind": "run", "exact_id": right})
        .raise_for_status()
        .json()["packet"]
    )
    assert [e["id"] for e in chosen["support"]] == [right]
    unscoped = send(client, discovery="Coastal panel", limit=8).raise_for_status().json()["packet"]
    assert any(link["meaning"].endswith("-membership") for link in unscoped["relationships"])


def test_exact_name_pages_only_authorized_matches(bench):
    client, app, service, left, right = bench
    others = [sample(service, n) for n in range(200, 225)]
    with service.database.connect() as db:
        db.execute(
            "UPDATE runs SET experiment_id=(SELECT experiment_id FROM runs WHERE id=?)", (left,)
        )
        db.execute(
            "UPDATE experiments SET name='Shared exact name' "
            "WHERE id=(SELECT experiment_id FROM runs WHERE id=?)",
            (left,),
        )
    allowed = [left, right, *others[18:]]
    app.state.intelligence_authorize = lambda item: item.id in allowed
    entity = {"kind": "run", "name": "Shared exact name"}
    seen = []
    for offset in range(0, len(allowed), 2):
        result = send(client, discovery="shared exact name", entity=entity, limit=2, offset=offset)
        packet = result.raise_for_status().json()["packet"]
        assert packet["decision"] == "clarify" and not packet["resolved"]
        assert len(packet["ambiguity"]) <= 2
        assert packet["routes"][0]["more"] is (offset + 2 < len(allowed))
        seen.extend(item["id"] for item in packet["ambiguity"])
    assert seen == sorted(allowed)
    for count in (0, 1, 2):
        app.state.intelligence_authorize = lambda item: item.id in allowed[:count]
        packet = (
            send(client, discovery="shared exact name", entity=entity, limit=2)
            .raise_for_status()
            .json()["packet"]
        )
        assert len(packet["resolved"]) == (count == 1)
        assert len(packet["ambiguity"]) == (2 if count == 2 else 0)
        assert packet["decision"] == (
            "clarify" if count == 2 else "abstain" if not count else "supported"
        )


def test_exact_name_page_is_bounded_on_large_match_set(bench):
    client, _, service, left, _ = bench
    with service.database.connect() as db:
        db.executemany(
            """INSERT INTO runs(id,experiment_id,dataset_version_id,status,started_at)
            SELECT ?,experiment_id,dataset_version_id,status,started_at FROM runs WHERE id=?""",
            [(f"{n:032x}", left) for n in range(1000, 2500)],
        )
    packet = (
        send(
            client,
            discovery="observatory 132",
            entity={"kind": "run", "name": "Observatory 132"},
            limit=20,
            offset=1482,
        )
        .raise_for_status()
        .json()["packet"]
    )
    assert packet["decision"] == "clarify" and not packet["resolved"]
    assert [item["id"] for item in packet["ambiguity"]] == [f"{n:032x}" for n in range(2481, 2500)]
    assert not packet["routes"][0]["more"]


def test_sgd_recipe_search_finds_completed_and_failed_runs(bench):
    client, _, service, completed, failed = bench
    with service.database.connect() as db:
        db.executemany(
            "INSERT INTO parameters(run_id,name,value_json) VALUES (?, 'model', ?)",
            [(completed, '"sgd"'), (failed, '"sgd"')],
        )
        db.execute("UPDATE runs SET status='FAILED' WHERE id=?", (failed,))
    for status, expected in (
        (None, {completed, failed}),
        ("FAILED", {failed}),
        ("COMPLETED", {completed}),
    ):
        result = send(client, discovery="sgd", kind="run", status=status).raise_for_status()
        assert {item["id"] for item in result.json()["packet"]["support"]} == expected
    alias = send(client, discovery="SGD classifier", kind="run").raise_for_status()
    hits = alias.json()["packet"]["support"]
    assert {item["id"] for item in hits} == {completed, failed}
    for item in hits:
        assert client.get(BASE + "evidence/" + item["citation"]).json() == item
    with service.database.connect() as db:
        db.execute("UPDATE parameters SET value_json='null' WHERE run_id=?", (failed,))
    refreshed = send(client, discovery="sgd", kind="run").raise_for_status()
    assert [item["id"] for item in refreshed.json()["packet"]["support"]] == [completed]


def test_pause_and_opt_in_trace(bench, monkeypatch):
    client, app, *_ = bench
    monkeypatch.setattr(app.state.intelligence, "busy", lambda: True)
    paused = send(client, fact="how many datasets", discovery="local").raise_for_status().json()
    assert paused["packet"]["routes"][1]["state"] == "busy"
    assert paused["packet"]["claims"][0]["decision"] == "supported"
    monkeypatch.setattr(app.state.intelligence, "supported", False)
    result = send(client, discovery="private_query_marker").raise_for_status().json()
    assert result["packet"]["routes"][0]["state"] == "unavailable"
    trace = (
        send(client, trace=True, discovery="private_query_marker")
        .raise_for_status()
        .json()["trace"]
    )
    assert "private_query_marker" not in trace and len(trace.encode()) <= 48 * 1024
    assert json.loads(trace)["version"] == 1


def test_source_filtered_access_withholds_aggregate_and_citations(bench):
    client, app, _, left, right = bench
    science = (
        send(client, fact="are these validation protocols equivalent", runs=[left, right])
        .raise_for_status()
        .json()["packet"]
    )
    app.state.intelligence_authorize = lambda e: e.id != left
    filtered = send(client, fact="how many datasets").raise_for_status().json()["packet"]
    assert filtered["decision"] == "abstain" and not filtered["authority"]
    assert client.get(BASE + "evidence/" + science["authority"][0]["citation"]).status_code == 404
