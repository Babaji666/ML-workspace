from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace

BASE = "/api/v1/intelligence"


@pytest.fixture
def records(tmp_path):
    w = Workspace.initialize(tmp_path / "test")
    app = create_app(w.root)
    s = WorkspaceService(w)
    v = s.ingest(BytesIO(b"x,y\n1,2\n"), "Café sample", "data.csv", uuid4().hex)
    r = s.create_run(v["id"], "River levels")
    with TestClient(app) as client:
        yield client, s, r


def test_verified_revision(records, tmp_path):
    c, s, r = records
    a = c.post(BASE + "/query", json={"q": "How many runs completed?"})
    assert a.status_code == 200
    answer = a.json()
    assert "0 of 1" in answer["message"]
    path = BASE + "/evidence/" + answer["items"][0]["citation"]
    assert c.get(path).json() == answer["items"][0]
    with TestClient(create_app(Workspace.initialize(tmp_path / "other").root)) as other:
        assert other.get(path).status_code == 404
    s.finish(r["id"], "COMPLETED")
    assert c.get(path).status_code == 409
    assert (
        c.post(
            BASE + "/query",
            json={
                "q": "Which completed runs used this dataset?",
                "dataset": r["dataset_version_id"],
            },
        ).json()["items"][0]["id"]
        == r["id"]
    )


@pytest.mark.parametrize(
    "q,state",
    [
        ("Which model is best?", "ambiguous"),
        ("What failed?", "insufficient_evidence"),
        ("Delete runs", "unsupported"),
        ("Which runs failed yesterday?", "unsupported"),
    ],
)
def test_abstention(records, q, state):
    c, _, _ = records
    assert c.post(BASE + "/query", json={"q": q}).json()["state"] == state
    assert c.post(BASE + "/query", json={"q": q, "path": "../other"}).status_code == 422


def test_snapshot_selection_and_equal_titles(records):
    c, s, r = records
    q = "Which runs used Café sample dataset version 1?"
    assert c.post(BASE + "/query", json={"q": q}).json()["items"][0]["id"] == r["id"]
    s.ingest(BytesIO(b"x,y\n2,3\n"), "Café sample", "data.csv", uuid4().hex)
    assert c.post(BASE + "/query", json={"q": q}).json()["state"] == "ambiguous"
    data = c.post(BASE + "/search", json={"q": "Café", "kind": "dataset"}).json()
    assert len({row["citation"] for row in data["items"]}) == 2
    assert len({row["digest"] for row in data["items"]}) == 2


def test_lab_owner_gate(tmp_path, monkeypatch):
    (tmp_path / "stale").write_text('{"qualified_offline":true,"models":{}}')
    for target in ("ml_workspace.llm_lab.claim", "ml_workspace.llm_ollama.Ollama.start_server"):
        monkeypatch.setattr(target, lambda *a, **kw: pytest.fail("Unexpected execution"))
    monkeypatch.setenv("MLW_OFFLINE_LAB", "1")
    monkeypatch.setenv("MLW_OLLAMA_QUALIFICATION", str(tmp_path / "stale"))
    monkeypatch.setattr("ml_workspace.llm_ollama.shutil.which", lambda _: "ollama.exe")
    w = Workspace.initialize(tmp_path / "local")
    with TestClient(create_app(w.root, local_port=19876), base_url="http://127.0.0.1:19876") as c:
        assert not c.get("/api/v1/lab/models").json().get("offline_verification_required")
        assert c.post("/api/v1/lab/offline/verify").status_code == 409
        assert (
            c.post(
                "/api/v1/lab/experiments",
                json={"prompt": "synthetic", "model": "a", "digest": "a" * 64},
            ).status_code
            == 409
        )
        assert c.get("/api/v1/overview").json()["runs"] == 0


def test_unsupported_and_unavailable_evidence(records):
    c, s, r = records
    other = s.create_run(r["dataset_version_id"], "Another run")
    for run in (r, other):
        s.finish(run["id"], "COMPLETED")
    pair = [r["id"], other["id"]]
    data = c.post(BASE + "/query", json={"q": "Can these runs be compared?", "runs": pair}).json()
    assert data["state"] == "incompatible"
    assert "Missing" in data["message"]
    assert c.get(BASE + "/evidence/" + data["items"][0]["citation"]).json() == data["items"][0]
    for q in ("x" * 513, "   "):
        assert c.post(BASE + "/search", json={"q": q}).status_code == 422
    assert c.post(BASE + "/query", json={"q": "What failed?", "limit": 51}).status_code == 422
    response = c.post(
        BASE + "/search", json={"q": "River"}, headers={"Origin": "https://example.invalid"}
    )
    assert response.status_code == 403
    assert response.json() == {
        "detail": "Cross-origin write refused.",
        "code": "cross_origin_write",
    }
