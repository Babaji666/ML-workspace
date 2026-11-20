"""Python HTTP client. Use one context-managed client per training script."""

from pathlib import Path
from uuid import uuid4

import httpx


class WorkspaceAPIError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        super().__init__(detail)


class Client:
    def __init__(
        self, url: str = "http://127.0.0.1:8000", *, transport: httpx.BaseTransport | None = None
    ):
        self.http = httpx.Client(base_url=url, timeout=60, transport=transport, trust_env=False)

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *args) -> None:
        self.http.close()

    def _response(self, method: str, path: str, **kwargs) -> httpx.Response:
        response = self.http.request(method, f"/api/v1{path}", **kwargs)
        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            raise WorkspaceAPIError(response.status_code, str(detail))
        return response

    def _request(self, method: str, path: str, **kwargs) -> dict:
        return self._response(method, path, **kwargs).json()

    def dataset_bytes(self, version_id: str) -> bytes:
        return self._response("GET", f"/dataset-versions/{version_id}/content").content

    def dataset_profile(self, version_id: str) -> dict:
        return self._request("GET", f"/dataset-versions/{version_id}/profile")

    def log_artifact(self, run_id: str, path: Path) -> dict:
        with path.open("rb") as handle:
            return self._request(
                "POST",
                f"/runs/{run_id}/artifacts",
                data={"name": path.name},
                files={"file": (path.name, handle, "application/octet-stream")},
            )

    def artifact_bytes(self, run_id: str, name: str) -> bytes:
        return self._response("GET", f"/runs/{run_id}/artifacts/{name}").content

    def ingest_csv(self, path: str | Path, name: str, *, operation_id: str | None = None) -> dict:
        """Reuse operation_id on a manual retry to avoid creating another logical version."""
        path = Path(path)
        with path.open("rb") as handle:
            return self._request(
                "POST",
                "/dataset-versions",
                data={"name": name, "operation_id": operation_id or str(uuid4())},
                files={"file": (path.name, handle, "text/csv")},
            )

    def get_dataset_version(self, version_id: str) -> dict:
        return self._request("GET", f"/dataset-versions/{version_id}")

    def create_run(
        self,
        dataset_version_id: str,
        experiment: str = "default",
        *,
        parent_run_id: str | None = None,
    ) -> dict:
        body = {"dataset_version_id": dataset_version_id, "experiment": experiment}
        if parent_run_id is not None:
            body["parent_run_id"] = parent_run_id
        return self._request(
            "POST",
            "/runs",
            json=body,
        )

    def log_values(
        self, run_id: str, *, parameters: dict | None = None, metrics: dict | None = None
    ) -> dict:
        return self._request(
            "POST",
            f"/runs/{run_id}/values",
            json={"parameters": parameters or {}, "metrics": metrics or {}},
        )

    def finish_run(self, run_id: str, status: str = "COMPLETED") -> dict:
        return self._request("POST", f"/runs/{run_id}/finish", json={"status": status})

    def get_run(self, run_id: str) -> dict:
        return self._request("GET", f"/runs/{run_id}")

    def check_storage(self) -> dict:
        return self._request("GET", "/storage/check")

    def compare_runs(self, left: str, right: str) -> dict:
        return self._request("GET", "/comparisons", params={"left": left, "right": right})

    def rerun(self, run_id: str) -> dict:
        from ml_workspace.reproduce import rerun

        return rerun(self, run_id)
