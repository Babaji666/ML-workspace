"""The Python installation serves the complete browser entry point offline."""

from html.parser import HTMLParser

from fastapi.testclient import TestClient

from ml_workspace.api import create_app
from ml_workspace.storage import Workspace


class AssetLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "script" and "src" in attributes:
            self.links.append(attributes["src"])
        elif tag == "link" and attributes.get("rel") == "stylesheet":
            self.links.append(attributes["href"])


def test_dashboard_serves_bundled_assets_separately_from_api(tmp_path):
    app = create_app(Workspace.initialize(tmp_path).root)
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200 and "text/html" in page.headers["content-type"]
        parser = AssetLinks()
        parser.feed(page.text)
        assert any(url.endswith(".js") for url in parser.links)
        assert any(url.endswith(".css") for url in parser.links)
        for url in parser.links:
            assert url.startswith("/dashboard-assets/")
            asset = client.get(url)
            assert asset.status_code == 200 and len(asset.content) > 0
        assert client.get("/api/v1/nonexistent").status_code == 404
        assert client.get("/dashboard-assets/workspace.json").status_code == 404


def test_browser_write_requires_same_origin(tmp_path):
    app = create_app(Workspace.initialize(tmp_path).root)
    with TestClient(app) as client:
        for origin in ("https://other.invalid", "null"):
            assert client.post("/api/v1/runs", headers={"Origin": origin}).status_code == 403
        # Both the same-origin browser and SDK reach normal request validation.
        assert (
            client.post(
                "/api/v1/runs", headers={"Origin": str(client.base_url).rstrip("/")}
            ).status_code
            == 422
        )
        assert client.post("/api/v1/runs").status_code == 422
        assert client.post("/api/v1/runs/unused/rerun").status_code == 403  # Non-loopback Host.


def test_local_server_accepts_only_loopback_hostnames(tmp_path):
    app = create_app(Workspace.initialize(tmp_path).root, local_port=8000)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        assert client.get("/api/v1/overview").status_code == 200
        assert client.get("/", headers={"Host": "localhost:8000"}).status_code == 200
        assert client.get("/api/v1/overview", headers={"Host": "other.invalid"}).status_code == 403
