"""Versioned HTTP interface. Storage writes stay in the local API process."""

import asyncio
import hashlib
import logging
import math
import sqlite3
from contextlib import asynccontextmanager, nullcontext
from importlib.metadata import version
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ml_workspace.api_contracts import (
    PLAYGROUND_REQUEST,
    Artifact,
    BuildResponse,
    CompactRunDetail,
    ComparisonResponse,
    DatasetProfile,
    DatasetSummary,
    DatasetVersion,
    DecisionPath,
    DetailError,
    Experiment,
    FullRunDetail,
    HealthResponse,
    Histogram,
    IncompatiblePair,
    LogEvent,
    LogPage,
    MetricKey,
    ModelDetail,
    ModelRegistration,
    OverviewResponse,
    Page,
    PairedPage,
    PairedRow,
    PredictionDetail,
    PredictionPage,
    PredictionUnavailable,
    RunResponse,
    RunSummary,
    UnavailablePair,
    WorkspaceResponse,
    binary_responses,
    json_responses,
    playground_responses,
    registry_responses,
)
from ml_workspace.build_identity import verify_build
from ml_workspace.database import Database
from ml_workspace.disagreements import LabelMatch, Outcome, paired_predictions
from ml_workspace.discovery import ReproductionReport, WorkspaceExplorer
from ml_workspace.errors import NotFound, WorkspaceError
from ml_workspace.llm_lab import Laboratory, mount_lab
from ml_workspace.local_access import allowed_origin, local_authority, reject
from ml_workspace.local_runner import LocalRunner
from ml_workspace.model_registry import inspect_model, model_page
from ml_workspace.playground import Playground
from ml_workspace.prediction_explorer import load_predictions
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import MAX_UPLOAD_BYTES, Workspace
from ml_workspace.studio import Studio, mount_studio
from ml_workspace.workspace_lock import serve_lock

logger = logging.getLogger(__name__)

Name = Annotated[str, Field(min_length=1, max_length=200, pattern=r"\S")]
PageLimit = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0, le=2**63 - 1)]
Search = Annotated[str, Query(max_length=200)]


class BlobFinding(BaseModel):
    digest: str
    message: str


class StorageCounts(BaseModel):
    missing: int
    damaged: int
    unreferenced: int
    temporary: int


class StorageReport(BaseModel):
    status: Literal["healthy", "warnings", "faults"]
    verified_blobs: int
    counts: StorageCounts
    missing_blobs: list[BlobFinding]
    damaged_blobs: list[BlobFinding]
    orphan_blobs: list[str]
    temporary_files: list[str]


class ScanFailure(BaseModel):
    detail: str


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_version_id: str
    parent_run_id: str | None = None
    rerun_operation_id: UUID | None = None
    experiment: Name = "default"


class ValuesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parameters: dict[Name, Any] = Field(default_factory=dict, max_length=100)
    metrics: dict[Name, float] = Field(default_factory=dict, max_length=100)

    @field_validator("parameters")
    @classmethod
    def scalar_parameters(cls, values):
        for value in values.values():
            if value is not None and type(value) not in (str, bool, int, float):
                raise ValueError("Parameters must be JSON scalar values.")
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError("Parameters must be finite.")
        return values

    @field_validator("metrics", mode="before")
    @classmethod
    def finite_metrics(cls, values):
        if not isinstance(values, dict):
            raise ValueError("Metrics must be a mapping.")
        for value in values.values():
            if type(value) not in (float, int) or not math.isfinite(value):
                raise ValueError("Metrics must be finite numbers.")
        return values


LogText = Annotated[
    str, Field(min_length=1, max_length=4096, pattern=r"^[^\x00]*[^\s\x00][^\x00]*$")
]


class LogInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    message: LogText


class FinishInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["COMPLETED", "FAILED"] = "COMPLETED"
    error_message: LogText | None = None


def create_app(workspace_path: Path, *, local_port: int | None = None) -> FastAPI:
    workspace = Workspace.open(workspace_path)
    database = Database(workspace)
    database.migrate()
    with database.connect(read_only=True) as connection:
        workspace_schema = connection.execute("PRAGMA user_version").fetchone()[0]
    installed_version = version("ml-workspace-local")
    build = verify_build(Path(__file__).parent, installed_version)
    service = WorkspaceService(workspace)
    runner = LocalRunner(local_port)
    explorer = WorkspaceExplorer(service)
    playground = Playground(service)
    studio = Studio(workspace, service, local_port)
    lab = Laboratory(service, local_port)

    @asynccontextmanager
    async def lifespan(app):
        ownership = serve_lock(workspace.root, name=".lab.lock") if local_port else nullcontext()
        with ownership:
            async with studio.lifespan(app):
                if local_port is not None:
                    await asyncio.to_thread(lab.recover)
                try:
                    yield
                finally:
                    app.state.intelligence.close()
                    await asyncio.to_thread(lab.shutdown)

    app = FastAPI(
        lifespan=lifespan,
        title="ML Workspace",
        version=installed_version,
        max_body_size=MAX_UPLOAD_BYTES + 1024 * 1024,
        form_limits={"max_files": 1, "max_fields": 2, "max_part_size": 4096},
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        # Do not echo invalid input: it may contain NaN or sensitive parameter values.
        details = [
            {"loc": item["loc"], "msg": item["msg"], "type": item["type"]}
            for item in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    @app.middleware("http")
    async def check_local_request(request: Request, call_next):
        # The Playground routes apply stricter local access checks and return
        # their own error envelope. Other endpoints keep the existing policy.
        parts = request.scope["path"].split("/")
        if len(parts) >= 6 and parts[:4] == ["", "api", "v1", "runs"] and parts[4]:
            if (request.method, parts[5:]) in (
                ("GET", ["playground"]),
                ("POST", ["playground", "predict"]),
            ):
                return await call_next(request)
        if local_port is not None and not local_authority(request, local_port):
            return reject(
                request,
                "wrong_host",
                "Use the local workspace URL.",
                document=request.scope["path"] == "/",
            )
        if request.method not in {"GET", "HEAD", "OPTIONS"} and not allowed_origin(
            request, check_referer=True
        ):
            return reject(request, "cross_origin_write", "Cross-origin write refused.")
        return await call_next(request)

    @app.exception_handler(WorkspaceError)
    async def workspace_error(request: Request, error: WorkspaceError):
        return JSONResponse(status_code=error.status_code, content={"detail": str(error)})

    @app.exception_handler(OSError)
    @app.exception_handler(sqlite3.Error)
    async def storage_error(request: Request, error: Exception):
        logger.exception("Workspace storage operation failed")
        return JSONResponse(
            status_code=500, content={"detail": "Workspace storage operation failed."}
        )

    mount_studio(app, studio)
    mount_lab(app, lab)
    from ml_workspace.intelligence import mount_intelligence

    mount_intelligence(app, service, studio)
    from ml_workspace.evidence_search import mount_search

    mount_search(app, service, studio)
    from ml_workspace.intelligence_packets import mount_packets

    mount_packets(app, service, build)

    @app.get("/api/v1/build", responses=json_responses(BuildResponse, no_store=True))
    def build_information():
        return JSONResponse(
            build | {"workspace_schema": workspace_schema}, headers={"Cache-Control": "no-store"}
        )

    @app.get("/api/v1/health", responses=json_responses(HealthResponse))
    def health():
        return {"status": "ok", "api_version": "1"}

    @app.post(
        "/api/v1/dataset-versions",
        responses=json_responses(
            DatasetVersion,
            errors=(
                400,
                409,
                413,
                422,
                500,
            ),
            write=True,
        ),
    )
    def ingest(
        name: Annotated[str, Form(min_length=1, max_length=200, pattern=r"\S")],
        operation_id: Annotated[UUID, Form()],
        file: Annotated[UploadFile, File()],
    ):
        return service.ingest(file.file, name, file.filename or "upload.csv", str(operation_id))

    @app.get("/api/v1/workspace", responses=json_responses(WorkspaceResponse))
    def workspace_identity():
        file = workspace.database
        identity = f"{file.resolve()}|{file.stat().st_ino}"
        with service.database.connect(read_only=True) as conn:
            default = conn.execute(
                "SELECT name FROM metrics WHERE name='validation_f1_macro' LIMIT 1"
            ).fetchone()
        return {
            "preference_scope": hashlib.sha256(identity.encode()).hexdigest(),
            "default_metric": default[0] if default else None,
        }

    @app.get("/api/v1/metric-keys", responses=json_responses(Page[MetricKey], errors=(422,)))
    def metric_keys(
        q: Search = "",
        experiment_id: str | None = None,
        limit: PageLimit = 25,
        offset: PageOffset = 0,
    ):
        return explorer.metric_keys(q, experiment_id, limit, offset)

    @app.get("/api/v1/overview", responses=json_responses(OverviewResponse))
    def overview():
        return explorer.overview()

    @app.get("/api/v1/experiments", responses=json_responses(Page[Experiment], errors=(422,)))
    def list_experiments(q: Search = "", limit: PageLimit = 25, offset: PageOffset = 0):
        return explorer.experiments(q, limit, offset)

    @app.get(
        "/api/v1/dataset-versions", responses=json_responses(Page[DatasetSummary], errors=(422,))
    )
    def list_versions(q: Search = "", limit: PageLimit = 25, offset: PageOffset = 0):
        return explorer.versions(q, limit, offset)

    @app.get(
        "/api/v1/runs",
        responses=json_responses(
            Page[RunSummary],
            errors=(
                422,
                500,
            ),
        ),
    )
    def list_runs(
        q: Search = "",
        status: Literal["RUNNING", "COMPLETED", "FAILED"] | None = None,
        experiment_id: str | None = None,
        dataset_version_id: str | None = None,
        parent_run_id: str | None = None,
        sort: Literal["newest", "oldest"] = "newest",
        limit: PageLimit = 25,
        offset: PageOffset = 0,
    ):
        return explorer.runs(
            q=q,
            status=status,
            experiment_id=experiment_id,
            dataset_version_id=dataset_version_id,
            parent_run_id=parent_run_id,
            sort=sort,
            limit=limit,
            offset=offset,
        )

    @app.get(
        "/api/v1/runs/{run_id}/detail",
        responses=json_responses(FullRunDetail | CompactRunDetail, errors=(404, 422, 500)),
    )
    def run_detail(run_id: str, artifact_view: Literal["full", "compact"] = "full"):
        return {
            **explorer.detail(run_id, compact=artifact_view == "compact"),
            "local_runner_available": bool(local_port),
        }

    @app.get(
        "/api/v1/runs/{run_id}/predictions",
        responses=json_responses(PredictionPage | PredictionUnavailable, errors=(404, 422, 500)),
    )
    def predictions(
        run_id: str,
        limit: PageLimit = 10,
        offset: PageOffset = 0,
        outcome: Literal["correct", "incorrect", "all"] = "all",
        actual: int | None = None,
        predicted: int | None = None,
    ):
        run = service.run(run_id)
        evidence = load_predictions(service, run)
        if evidence is None:
            return {
                "available": False,
                "reason": (
                    "Validation predictions were not recorded for this run."
                    if run["status"] == "COMPLETED"
                    else "Prediction inspection requires a completed run."
                ),
            }
        return evidence.page(limit, offset, outcome, actual, predicted)

    @app.get(
        "/api/v1/runs/{run_id}/predictions/{row_index}",
        responses=json_responses(PredictionDetail, errors=(404, 422, 500)),
    )
    def prediction_detail(run_id: str, row_index: Annotated[int, Field(ge=0, le=2**63 - 1)]):
        run = service.run(run_id)
        evidence = load_predictions(service, run)
        if evidence is None:
            raise NotFound("Recorded validation predictions are unavailable.")
        return evidence.detail(row_index)

    @app.get("/api/v1/models", responses=json_responses(Page[ModelRegistration], errors=(422,)))
    def models(
        q: Search | None = None,
        run_id: str | None = None,
        experiment_id: str | None = None,
        dataset_version_id: str | None = None,
        limit: Annotated[int, Query(ge=1, le=50)] = 25,
        offset: PageOffset = 0,
    ):
        return model_page(
            service,
            q=q,
            run_id=run_id,
            experiment_id=experiment_id,
            dataset_version_id=dataset_version_id,
            limit=limit,
            offset=offset,
        )

    @app.get("/api/v1/models/{run_id}/{name}", responses=registry_responses(ModelDetail))
    async def model_detail(request: Request, run_id: str, name: str):
        return await playground.request(
            request, run_id, local_port, inspection=lambda: inspect_model(service, run_id, name)
        )

    @app.get(
        "/api/v1/models/{run_id}/{name}/decision-path/{row_index}",
        responses=registry_responses(DecisionPath),
    )
    async def decision_path(
        request: Request,
        run_id: str,
        name: str,
        row_index: Annotated[int, Field(ge=0, le=2**63 - 1)],
    ):
        return await playground.request(
            request,
            run_id,
            local_port,
            inspection=lambda: inspect_model(service, run_id, name, row_index),
        )

    @app.get("/api/v1/runs/{run_id}/playground", responses=playground_responses())
    @app.post(
        "/api/v1/runs/{run_id}/playground/predict",
        responses=playground_responses(prediction=True),
        openapi_extra=PLAYGROUND_REQUEST,
    )
    async def model_playground(run_id: str, request: Request):
        return await playground.request(request, run_id, local_port)

    @app.post(
        "/api/v1/runs/{run_id}/rerun",
        status_code=201,
        responses=json_responses(
            ReproductionReport,
            status=201,
            errors=(404, 409, 422, 500, 503, 504),
            write=True,
            additional_forbidden=DetailError,
        ),
    )
    def rerun(run_id: str, request: Request, operation_id: UUID | None = None):
        if not local_authority(request, local_port):
            raise HTTPException(403, "Use the local dashboard address for this action.")
        service.run(run_id)
        if operation_id is None:
            return runner.repeat(run_id)
        token = str(operation_id)
        result = service.rerun_result(run_id, token)
        if result is not None:
            return result
        return runner.repeat(run_id, operation_id=token)

    @app.get(
        "/api/v1/dataset-versions/{version_id}",
        responses=json_responses(
            DatasetVersion,
            errors=(
                404,
                500,
            ),
        ),
    )
    def dataset_version(version_id: str):
        return service.dataset_version(version_id)

    @app.post(
        "/api/v1/runs",
        status_code=201,
        responses=json_responses(
            RunResponse,
            status=201,
            errors=(
                404,
                409,
                422,
                500,
            ),
            write=True,
        ),
    )
    def create_run(body: RunInput):
        return service.create_run(
            body.dataset_version_id,
            body.experiment,
            body.parent_run_id,
            rerun_operation_id=str(body.rerun_operation_id) if body.rerun_operation_id else None,
        )

    @app.get(
        "/api/v1/comparisons/predictions",
        responses=json_responses(
            PairedPage | IncompatiblePair | UnavailablePair, errors=(404, 422, 500)
        ),
    )
    def paired_page(
        left: str,
        right: str,
        limit: PageLimit = 10,
        offset: PageOffset = 0,
        label_match: LabelMatch = "different",
        outcome: Outcome = "all",
        include_class_labels: bool = False,
    ):
        return paired_predictions(
            service,
            left,
            right,
            limit=limit,
            offset=offset,
            label_match=label_match,
            outcome=outcome,
            include_class_labels=include_class_labels,
        )

    @app.get(
        "/api/v1/comparisons/predictions/{row_index}",
        responses=json_responses(
            PairedRow | IncompatiblePair | UnavailablePair, errors=(404, 422, 500)
        ),
    )
    def paired_row(
        left: str,
        right: str,
        row_index: Annotated[int, Field(ge=0, le=2**63 - 1)],
        include_class_labels: bool = False,
    ):
        return paired_predictions(
            service, left, right, index=row_index, include_class_labels=include_class_labels
        )

    @app.get(
        "/api/v1/comparisons", responses=json_responses(ComparisonResponse, errors=(404, 422, 500))
    )
    def comparison(left: str, right: str):
        from ml_workspace.comparison import compare
        from ml_workspace.service import STUDIO_KEY
        from ml_workspace.studio_comparison import studio_pair

        runs = service.run(left), service.run(right)
        if all(STUDIO_KEY in run["parameters"] for run in runs):
            return studio_pair(service, *runs)[0]
        return compare(*runs, service.read_artifact)

    def download(digest: str, filename: str):
        service.store.verify(digest)
        return FileResponse(
            service.store.path(digest), media_type="application/octet-stream", filename=filename
        )

    @app.get(
        "/api/v1/dataset-versions/{version_id}/content",
        response_class=FileResponse,
        responses=binary_responses(),
    )
    def dataset_content(version_id: str):
        version = service.dataset_version(version_id)
        # Upload metadata may have originated from a different operating system.
        basename = version["source_name"].replace("\\", "/").rsplit("/", 1)[-1]
        filename = basename if basename.strip(". ") and basename.isprintable() else "dataset.csv"
        return download(version["digest"], filename)

    def verified_dataset_path(version_id: str) -> Path:
        digest = service.dataset_version(version_id)["digest"]
        service.store.verify(digest)
        return service.store.path(digest)

    @app.get(
        "/api/v1/dataset-versions/{version_id}/profile",
        responses=json_responses(
            DatasetProfile,
            errors=(
                404,
                422,
                500,
            ),
        ),
    )
    def dataset_profile(version_id: str):
        from ml_workspace.profile import profile_csv

        return profile_csv(verified_dataset_path(version_id))

    @app.get(
        "/api/v1/dataset-versions/{version_id}/histogram",
        responses=json_responses(
            Histogram,
            errors=(
                404,
                422,
                500,
            ),
        ),
    )
    def dataset_histogram(
        version_id: str, column: str, bins: Annotated[int, Query(ge=2, le=64)] = 12
    ):
        from ml_workspace.profile import histogram_csv

        return histogram_csv(verified_dataset_path(version_id), column, bins)

    @app.get(
        "/api/v1/runs/{run_id}/artifacts",
        responses=json_responses(
            Page[Artifact],
            errors=(
                404,
                422,
                500,
            ),
        ),
    )
    def list_artifacts(run_id: str, limit: PageLimit = 50, offset: PageOffset = 0):
        return service.artifact_page(run_id, limit, offset)

    @app.post(
        "/api/v1/runs/{run_id}/artifacts",
        responses=json_responses(
            Artifact,
            errors=(
                400,
                404,
                409,
                413,
                422,
                500,
            ),
            write=True,
        ),
    )
    def upload_artifact(
        run_id: str,
        name: Annotated[str, Form(max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")],
        file: UploadFile,
    ):
        return service.save_artifact(run_id, name, file.file)

    @app.get(
        "/api/v1/runs/{run_id}/artifacts/{name}",
        response_class=FileResponse,
        responses=binary_responses(),
    )
    def artifact_content(run_id: str, name: str):
        return download(service.artifact_digest(run_id, name), name)

    @app.get(
        "/api/v1/runs/{run_id}",
        responses=json_responses(
            RunResponse,
            errors=(
                404,
                500,
            ),
        ),
    )
    def run(run_id: str):
        return service.run(run_id)

    @app.post(
        "/api/v1/runs/{run_id}/values",
        responses=json_responses(
            RunResponse,
            errors=(
                404,
                409,
                422,
                500,
            ),
            write=True,
        ),
    )
    def log_values(run_id: str, body: ValuesInput):
        return service.log_values(run_id, body.parameters, body.metrics)

    @app.post(
        "/api/v1/runs/{run_id}/logs",
        responses=json_responses(
            LogEvent,
            errors=(
                404,
                409,
                422,
                500,
            ),
            write=True,
        ),
    )
    def append_log(run_id: str, body: LogInput):
        return service.append_log(run_id, str(body.event_id), body.level, body.message)

    @app.get(
        "/api/v1/runs/{run_id}/logs",
        responses=json_responses(
            LogPage,
            errors=(
                404,
                422,
                500,
            ),
        ),
    )
    def list_logs(run_id: str, after: PageOffset = 0, limit: PageLimit = 50):
        return service.list_logs(run_id, after, limit)

    @app.post(
        "/api/v1/runs/{run_id}/finish",
        responses=json_responses(
            RunResponse,
            errors=(
                404,
                409,
                422,
                500,
            ),
            write=True,
        ),
    )
    def finish(run_id: str, body: FinishInput):
        run = service.finish(run_id, body.status, body.error_message)
        if run["parent_run_id"] and run["status"] == "COMPLETED":
            try:
                explorer.verify(run)
            except Exception:
                logger.info("Could not verify completed rerun %s", run_id, exc_info=True)
        return run

    @app.get(
        "/api/v1/storage/check",
        response_model=StorageReport,
        responses={
            409: {"model": StorageReport, "description": "Missing or damaged referenced content"},
            500: {"model": ScanFailure, "description": "Storage check could not finish"},
        },
    )
    def check(response: Response):
        report = service.check()
        if report["status"] == "faults":
            response.status_code = 409
        return report

    dashboard = Path(__file__).with_name("static")
    app.mount("/dashboard-assets", StaticFiles(directory=dashboard), name="dashboard-assets")

    @app.get("/", include_in_schema=False)
    def dashboard_index():
        return FileResponse(
            dashboard / "index.html",
            headers={
                "Cache-Control": "no-cache",
                "Content-Security-Policy": (
                    "default-src 'self'; connect-src 'self'; script-src 'self'; "
                    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
                ),
            },
        )

    return app
