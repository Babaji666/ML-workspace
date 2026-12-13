"""Public model-free packet tests using fresh disposable evidence."""

import json

import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace
from tests.test_c3_science import sample

BASE = "/api/v1/intelligence/"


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
