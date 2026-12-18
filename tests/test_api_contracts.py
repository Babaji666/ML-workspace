from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.sdk import Client
from ml_workspace.storage import Workspace


def test_small_json_contracts(tmp_path):
    app = create_app(Workspace.initialize(tmp_path / "workspace").root, local_port=8111)
    with TestClient(app, base_url="http://localhost:8111") as client:
        spec = client.get("/openapi.json").json()
        for path in ("health", "build", "overview"):
            route = f"/api/v1/{path}"
            schema = spec["paths"][route]["get"]["responses"]["200"]["content"]["application/json"][
                "schema"
            ]
            properties = spec["components"]["schemas"][schema["$ref"].rsplit("/", 1)[1]]
            response = client.get(route)
            assert set(properties["required"]) == set(response.json())
            assert response.status_code == 200
        assert client.get("/api/v1/health").json() == {"status": "ok", "api_version": "1"}
        assert client.get("/api/v1/build").headers["cache-control"] == "no-store"

    assert Client.overview.__annotations__["return"].__name__ == "OverviewResponse"


def test_binary_response_documentation(tmp_path):
    app = create_app(Workspace.initialize(tmp_path / "workspace").root)
    for path in (
        "/api/v1/dataset-versions/{version_id}/content",
        "/api/v1/runs/{run_id}/artifacts/{name}",
    ):
        responses = app.openapi()["paths"][path]["get"]["responses"]
        assert set(responses["200"]["content"]) == {"application/octet-stream"}
        assert "Content-Range" in responses["206"]["headers"]
        assert "text/plain" in responses["416"]["content"]


def test_playground_streaming_request_is_described(tmp_path):
    app = create_app(Workspace.initialize(tmp_path / "workspace").root)
    operation = app.openapi()["paths"]["/api/v1/runs/{run_id}/playground/predict"]["post"]
    schema = operation["requestBody"]["content"]["application/json"]["schema"]
    assert set(schema["required"]) == {
        "expected_model_digest",
        "expected_evaluator_revision",
        "features",
    }
    assert "Retry-After" in operation["responses"]["429"]["headers"]


def test_openapi_catalog_documents_all_success_shapes(tmp_path):
    app = create_app(Workspace.initialize(tmp_path / "workspace").root)
    blanks = set()
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            success = (
                operation["responses"].get("200")
                or operation["responses"].get("201")
                or operation["responses"]["202"]
            )
            content = success.get("content", {})
            if content.get("application/json", {}).get("schema") == {}:
                blanks.add((method, path))
    assert not blanks
    paths = app.openapi()["paths"]
    assert (
        sum(
            len(ops)
            for path, ops in paths.items()
            if not path.startswith(("/api/v1/lab/", "/api/v1/intelligence/"))
        )
        == 41
    )
    assert {p.rsplit("/", 1)[-1] for p in paths if p.startswith("/api/v1/intelligence/")} == {
        "query",
        "packet",
        "{citation}",
        "search",
        "capabilities",
        "status",
    }
    packet = paths["/api/v1/intelligence/packet"]["post"]
    payload = packet["requestBody"]["content"]["application/json"]["schema"]
    assert payload["properties"]["request"]["properties"]["mode"]["enum"] == [
        "auto",
        "structured",
        "lexical",
    ]
    assert {
        (path.removeprefix("/api/v1/lab"), method)
        for path, ops in paths.items()
        if path.startswith("/api/v1/lab/")
        for method in ops
    } == {
        ("/models", "get"),
        ("/inspect", "post"),
        ("/offline/verify", "post"),
        ("/experiments", "get"),
        ("/experiments", "post"),
        ("/experiments/{operation}", "get"),
        ("/experiments/{operation}/cancel", "post"),
        ("/experiments/{operation}/stream", "get"),
    }
