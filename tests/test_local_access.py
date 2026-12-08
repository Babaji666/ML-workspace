import pytest
from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.storage import Workspace


@pytest.fixture
def client(tmp_path):
    app = create_app(Workspace.initialize(tmp_path / "workspace").root, local_port=8111)
    with TestClient(app, base_url="http://localhost:8111") as http:
        yield http


@pytest.mark.parametrize(
    "authority", ["localhost:8112", "localhost:", "localhost", "[::1]:8111", "bad.invalid"]
)
def test_authority_and_document_contract(client, authority):
    headers = {"Host": authority, "Accept": "text/html"}
    document = client.get("/", headers=headers)
    assert document.status_code == 403
    assert "Local access required" in document.text
    assert document.headers["cache-control"] == "no-store"
    assert document.headers["referrer-policy"] == "no-referrer"
    assert document.headers["x-content-type-options"] == "nosniff"
    response = client.get("/api/v1/runs", headers=headers)
    assert response.status_code == 403
    assert response.json() == {"detail": "Use the local workspace URL.", "code": "wrong_host"}


@pytest.mark.parametrize(
    "content_type", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data"]
)
def test_refused_before_workspace_mutation(client, content_type):
    before = client.get("/api/v1/overview").json()
    response = client.post(
        "/api/v1/runs", headers={"Origin": "null", "Content-Type": content_type}, content="private"
    )
    assert response.status_code == 403
    assert response.json() == {
        "detail": "Cross-origin write refused.",
        "code": "cross_origin_write",
    }
    assert client.get("/api/v1/overview").json() == before


@pytest.mark.parametrize("hosts", [[], [(b"host", b"localhost:8111")] * 2])
def test_invalid_host_asgi_scope(client, hosts):
    import asyncio

    sent = []

    async def send(message):
        sent.append(message)

    async def receive():
        return {"type": "http.request", "body": b""}

    scope = {
        "type": "http",
        "method": "GET",
        "scheme": "http",
        "path": "/api/v1/runs",
        "query_string": b"",
        "headers": hosts,
        "server": ("localhost", 8111),
    }
    asyncio.run(client.app(scope, receive, send))
    assert sent[0]["status"] == 403


def test_parser_rejection_precedes_asgi_dispatch(tmp_path):
    import socket

    from test_playground import loopback

    workspace = Workspace.initialize(tmp_path / "parser")
    app = create_app(workspace.root)
    requests = []

    async def observed(scope, receive, send):
        if scope["type"] == "http":
            requests.append(scope["path"])
        await app(scope, receive, send)

    before = workspace.database.read_bytes()
    with loopback(observed) as port:
        for fields in (b"", b"Host: localhost\r\nHost: localhost\r\n"):
            with socket.create_connection(("127.0.0.1", port), timeout=3) as connection:
                connection.sendall(b"GET /api/v1/runs HTTP/1.1\r\n" + fields + b"\r\n")
                response = connection.makefile("rb")
                assert response.readline().startswith(b"HTTP/1.1 400 ")
                assert b"Invalid HTTP request received." in response.read()
    assert requests == []
    assert workspace.database.read_bytes() == before
