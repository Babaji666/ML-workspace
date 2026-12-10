"""Python HTTP client. Use one context-managed client per training script."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx

from ml_workspace.api_contracts import (
    Artifact,
    ComparisonResponse,
    DatasetProfile,
    DatasetVersion,
    EvidenceRef,
    Histogram,
    IntelligenceReply,
    LogEvent,
    LogPage,
    OverviewResponse,
    RunResponse,
)


class WorkspaceAPIError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        super().__init__(detail)


class StorageIntegrityError(WorkspaceAPIError):
    def __init__(self, report: dict):
        self.report = report
        super().__init__(409, "The workspace contains missing or damaged files.")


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
                body = response.json()
                if (
                    path == "/storage/check"
                    and response.status_code == 409
                    and body.get("status") == "faults"
                ):
                    raise StorageIntegrityError(body)
                detail = body.get("detail", response.text)
            except ValueError:
                detail = response.text
            raise WorkspaceAPIError(response.status_code, str(detail))
        return response

    def _request(self, method: str, path: str, **kwargs) -> dict:
        return self._response(method, path, **kwargs).json()

    def ask(self, question: str, **scope) -> IntelligenceReply:
        return self._request("POST", "/intelligence/query", json={"q": question, **scope})

    def search_evidence(self, words: str, **scope) -> IntelligenceReply:
        return self._request("POST", "/intelligence/search", json={"q": words, **scope})

    def inspect_evidence(self, citation: str) -> EvidenceRef:
        allowed = "abcdefghijklmnopqrstuvwxyz0123456789._-"
        if not citation or citation in {".", ".."} or not all(c in allowed for c in citation):
            raise ValueError("Invalid citation.")
        return self._request("GET", f"/intelligence/evidence/{citation}")

    def dataset_bytes(self, version_id: str) -> bytes:
        return self._response("GET", f"/dataset-versions/{version_id}/content").content

    def dataset_profile(self, version_id: str) -> DatasetProfile:
        return self._request("GET", f"/dataset-versions/{version_id}/profile")

    def dataset_histogram(self, version_id: str, column: str, bins: int = 12) -> Histogram:
        return self._request(
            "GET",
            f"/dataset-versions/{version_id}/histogram",
            params={"column": column, "bins": bins},
        )

    def log_artifact(self, run_id: str, path: Path) -> Artifact:
        with path.open("rb") as handle:
            return self._request(
                "POST",
                f"/runs/{run_id}/artifacts",
                data={"name": path.name},
                files={"file": (path.name, handle, "application/octet-stream")},
            )

    def artifact_bytes(self, run_id: str, name: str) -> bytes:
        return self._response("GET", f"/runs/{run_id}/artifacts/{name}").content

    def ingest_csv(
        self, path: str | Path, name: str, *, operation_id: str | None = None
    ) -> DatasetVersion:
        """Reuse operation_id on a manual retry to avoid creating another logical version."""
        path = Path(path)
        with path.open("rb") as handle:
            return self._request(
                "POST",
                "/dataset-versions",
                data={"name": name, "operation_id": operation_id or str(uuid4())},
                files={"file": (path.name, handle, "text/csv")},
            )

    def get_dataset_version(self, version_id: str) -> DatasetVersion:
        return self._request("GET", f"/dataset-versions/{version_id}")

    def create_run(
        self,
        dataset_version_id: str,
        experiment: str = "default",
        *,
        parent_run_id: str | None = None,
        rerun_operation_id: str | None = None,
    ) -> RunResponse:
        body = {"dataset_version_id": dataset_version_id, "experiment": experiment}
        if parent_run_id is not None:
            body["parent_run_id"] = parent_run_id
        if rerun_operation_id is not None:
            body["rerun_operation_id"] = rerun_operation_id
        return self._request(
            "POST",
            "/runs",
            json=body,
        )

    def log_values(
        self, run_id: str, *, parameters: dict | None = None, metrics: dict | None = None
    ) -> RunResponse:
        return self._request(
            "POST",
            f"/runs/{run_id}/values",
            json={"parameters": parameters or {}, "metrics": metrics or {}},
        )

    def log_message(
        self, run_id: str, message: str, *, level: str = "INFO", event_id: str | None = None
    ) -> LogEvent:
        """Pass the same UUID when retrying a message whose response was lost."""
        return self._request(
            "POST",
            f"/runs/{run_id}/logs",
            json={"event_id": event_id or str(uuid4()), "level": level, "message": message},
        )

    def run_logs(self, run_id: str, *, after: int = 0, limit: int = 50) -> LogPage:
        return self._request("GET", f"/runs/{run_id}/logs", params={"after": after, "limit": limit})

    def finish_run(
        self, run_id: str, status: str = "COMPLETED", *, error_message: str | None = None
    ) -> RunResponse:
        body = {"status": status}
        if error_message is not None:
            body["error_message"] = error_message
        return self._request("POST", f"/runs/{run_id}/finish", json=body)

    @contextmanager
    def tracked_run(
        self,
        dataset_version_id: str,
        experiment: str = "default",
        *,
        parent_run_id: str | None = None,
        rerun_operation_id: str | None = None,
    ) -> Iterator[str]:
        """Close a run on success, or atomically record a training exception and failed status."""
        run_id = self.create_run(
            dataset_version_id,
            experiment,
            parent_run_id=parent_run_id,
            rerun_operation_id=rerun_operation_id,
        )["id"]
        try:
            yield run_id
        except BaseException as error:
            try:
                message = f"{type(error).__name__}: {error}".replace("\0", " ")[:4096]
                self.finish_run(run_id, "FAILED", error_message=message)
            except Exception as recording_error:
                error.add_note(f"Could not confirm FAILED for run {run_id}: {recording_error}")
            raise
        else:
            self.finish_run(run_id)

    def get_run(self, run_id: str) -> RunResponse:
        return self._request("GET", f"/runs/{run_id}")

    def overview(self) -> OverviewResponse:
        return self._request("GET", "/overview")

    def list_runs(
        self,
        *,
        q: str = "",
        status: str | None = None,
        experiment_id: str | None = None,
        dataset_version_id: str | None = None,
        parent_run_id: str | None = None,
        sort: str = "newest",
        limit: int = 25,
        offset: int = 0,
    ) -> dict:
        params = {
            "q": q,
            "status": status,
            "experiment_id": experiment_id,
            "dataset_version_id": dataset_version_id,
            "parent_run_id": parent_run_id,
            "sort": sort,
            "limit": limit,
            "offset": offset,
        }
        return self._request(
            "GET", "/runs", params={k: v for k, v in params.items() if v is not None}
        )

    def list_experiments(self, *, q: str = "", limit: int = 25, offset: int = 0) -> dict:
        return self._request(
            "GET", "/experiments", params={"q": q, "limit": limit, "offset": offset}
        )

    def list_dataset_versions(self, *, q: str = "", limit: int = 25, offset: int = 0) -> dict:
        return self._request(
            "GET", "/dataset-versions", params={"q": q, "limit": limit, "offset": offset}
        )

    def run_detail(self, run_id: str) -> dict:
        return self._request("GET", f"/runs/{run_id}/detail")

    def check_storage(self) -> dict:
        return self._request("GET", "/storage/check")

    def compare_runs(self, left: str, right: str) -> ComparisonResponse:
        return self._request("GET", "/comparisons", params={"left": left, "right": right})

    def rerun(self, run_id: str) -> dict:
        from ml_workspace.reproduce import rerun

        return rerun(self, run_id)
