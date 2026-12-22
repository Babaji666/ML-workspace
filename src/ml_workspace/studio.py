"""Local Training Studio admission, worker ownership and lifecycle."""

import asyncio
import csv
import json
import logging
import multiprocessing as mp
import sys
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from importlib.util import find_spec
from multiprocessing.connection import wait
from multiprocessing.shared_memory import SharedMemory
from uuid import UUID

from fastapi import FastAPI, Request
from pydantic import ValidationError

from ml_workspace.api_contracts import (
    ClusterEvaluation,
    RegressionEvaluation,
    StudioColumns,
    StudioEvaluation,
    StudioJob,
    StudioRecipes,
    json_responses,
)
from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.errors import Conflict, InvalidInput
from ml_workspace.prediction_explorer import _verified_bytes
from ml_workspace.profile_worker import _worker_job
from ml_workspace.studio_recipes import (
    CLUSTERS,
    DEADLINE,
    EVIDENCE_NAME,
    MAX_CONTROL,
    MAX_DATA,
    MAX_EVIDENCE,
    MAX_MODEL,
    MEMORY,
    RECIPES,
    REGRESSION_RECIPES,
    StudioConfig,
    csv_rows,
    header,
)
from ml_workspace.studio_runs import (
    claim,
    fail,
    failures_to_recover,
    get_job,
    publish,
    record_event,
    validate_evidence,
)
from ml_workspace.studio_training import encode, worker
from ml_workspace.workspace_lock import serve_lock

logger = logging.getLogger(__name__)


@dataclass
class Job:
    run_id: str
    cancelled: threading.Event = field(default_factory=threading.Event)
    state: dict = field(default_factory=lambda: {"phase": "validating"})
    started: float = field(default_factory=time.monotonic)
    history: list[dict] = field(default_factory=list)
    thread: threading.Thread | None = None


class Studio:
    def __init__(self, workspace, service, local_port):
        self.workspace = workspace
        self.service = service
        self.supported = (
            sys.platform == "win32" and local_port is not None and find_spec("sklearn") is not None
        )
        self.enabled = False
        self.mutex = threading.Lock()
        self.readers = threading.BoundedSemaphore(2)
        self.active = None

    @asynccontextmanager
    async def lifespan(self, _app):
        if not self.supported:
            yield
            return
        with serve_lock(self.workspace.root, name=".studio.lock"):
            for run_id in failures_to_recover(self.service):
                fail(
                    self.service,
                    run_id,
                    "interrupted",
                    "Training was interrupted by server shutdown.",
                )
            self.enabled = True
            try:
                yield
            finally:
                self.enabled = False
                with self.mutex:
                    running = self.active
                    if running is not None:
                        running.cancelled.set()
                if running is not None and running.thread is not None:
                    await asyncio.to_thread(running.thread.join)

    @contextmanager
    def read(self):
        if not self.readers.acquire(blocking=False):
            raise Conflict("Studio inspection is busy. Retry shortly.")
        try:
            yield
        finally:
            self.readers.release()

    def start(self, request: StudioConfig):
        if not self.enabled:
            raise Conflict(
                "Training Studio requires the installed Windows runtime with ML dependencies."
            )
        config = request.resolved()
        if len(encode(config)) > MAX_CONTROL:
            raise InvalidInput("Training configuration exceeds the Studio request budget.")
        version = self.service.dataset_version(config["dataset_version_id"])
        if version["size_bytes"] > MAX_DATA:
            raise InvalidInput("Studio snapshots are limited to 8 MiB.")
        with self.mutex:
            if not self.enabled:
                raise Conflict("Training Studio is shutting down.")
            if self.active is not None and self.active.run_id != request.operation_id.hex:
                # A retry may inspect its own terminal job even during another fit.
                from ml_workspace.errors import NotFound

                try:
                    get_job(self.service, request.operation_id)
                except NotFound as error:
                    raise Conflict(
                        "Training Studio is busy. Retry after the active job exits."
                    ) from error
            created = claim(self.service, request.operation_id, config)
            if created:
                job = Job(request.operation_id.hex)
                self.active = job
                job.thread = threading.Thread(
                    target=self._execute, args=(job, config, version), daemon=True
                )
                try:
                    job.thread.start()
                except RuntimeError:
                    fail(
                        self.service,
                        job.run_id,
                        "launch_failed",
                        "Could not start the training supervisor.",
                    )
                    self.active = None
                    raise
        return self.status(request.operation_id)

    def status(self, operation):
        saved = get_job(self.service, operation)
        with self.mutex:
            running = self.active
            if (
                saved["status"] == "RUNNING"
                and running is not None
                and running.run_id == operation.hex
            ):
                return {
                    "run_id": saved["run_id"],
                    **running.state,
                    "phase": "cancelling" if running.cancelled.is_set() else running.state["phase"],
                    "elapsed_seconds": round(time.monotonic() - running.started, 2),
                    "epochs": list(running.history),
                }
        phase = saved["status"].lower()
        result = {"run_id": saved["run_id"], "phase": phase}
        if phase == "failed":
            events = self.service.list_logs(saved["run_id"], 0, 100)["items"]
            terminal = next(
                (event for event in reversed(events) if event["event_id"].startswith("studio.")),
                None,
            )
            if terminal and terminal["event_id"] != "studio.claim":
                result["detail"] = terminal["message"]
                if terminal["event_id"] == "studio.cancelled":
                    result["phase"] = "cancelled"
        return result

    def cancel(self, operation):
        get_job(self.service, operation)
        with self.mutex:
            if self.active is not None and self.active.run_id == operation.hex:
                self.active.cancelled.set()
        return self.status(operation)

    def _execute(self, job, config, version):
        try:
            raw = _verified_bytes(self.service, version, MAX_DATA)
            if job.cancelled.is_set():
                raise InvalidInput("Training was cancelled.")
            record_event(self.service, job.run_id, "verified", "Dataset digest verified.")
            evidence, binary = self._run_worker(job, config, raw)
            export = evidence.pop("_numeric", None)
            validate_evidence(raw, config, evidence)
            if export is not None:
                from ml_workspace.studio_inference import reconcile
                from ml_workspace.studio_recipes import read_inputs

                matrix, _ = read_inputs(raw, config)
                reconcile(export, evidence, matrix)
            record_event(self.service, job.run_id, "reconciled", "Evaluation evidence reconciled.")
            with self.mutex:
                self._check_lifetime(job)
                publish(
                    self.service, job.run_id, version["digest"], evidence, binary, export=export
                )
                self.active = None
        except (InvalidInput, csv.Error) as error:
            reason = "cancelled" if job.cancelled.is_set() else "invalid_training"
            message = "Training was cancelled." if reason == "cancelled" else str(error)
            with self.mutex:
                fail(self.service, job.run_id, reason, message)
                self.active = None
        except Exception:
            logger.exception("Studio worker failed.")
            reason = "cancelled" if job.cancelled.is_set() else "worker_failed"
            message = (
                "Training was cancelled." if reason == "cancelled" else "Training could not finish."
            )
            fail(self.service, job.run_id, reason, message)
        finally:
            with self.mutex:
                if self.active is job:
                    self.active = None

    def _run_worker(self, job, config, raw):
        context = mp.get_context("spawn")
        parent, child = context.Pipe(duplex=False)
        ready = context.Event()
        memory = SharedMemory(create=True, size=len(raw))
        try:
            memory.buf[:] = raw
            process = context.Process(
                target=worker, args=(child, ready, memory.name, len(raw), config), daemon=True
            )
            return self._supervise(job, process, parent, child, ready)
        finally:
            memory.close()
            memory.unlink()

    def _supervise(self, job, process, parent, child, ready):
        with parent, child:
            process.start()
            child.close()
            try:
                with _worker_job(process, MEMORY, single_process=True):
                    self._check_lifetime(job)
                    ready.set()
                    evidence, binary = self._receive(job, parent, process)
                    while process.exitcode is None:
                        self._check_lifetime(job)
                        process.join(0.05)
                    if process.exitcode != 0:
                        raise InvalidInput("Training process did not exit successfully.")
                    return evidence, binary
            except (EOFError, OSError) as error:
                raise InvalidInput(
                    "Training process exited before producing complete evidence."
                ) from error
            finally:
                if process.is_alive():
                    process.kill()
                process.join()
                process.close()

    @staticmethod
    def _check_lifetime(job):
        if job.cancelled.is_set():
            raise InvalidInput("Training was cancelled.")
        if time.monotonic() - job.started >= DEADLINE:
            raise InvalidInput("Training exceeded its time budget.")

    def _receive(self, job, parent, process):
        def frame(limit):
            while True:
                self._check_lifetime(job)
                readable = wait([parent, process.sentinel], timeout=0.05)
                if parent in readable:
                    return parent.recv_bytes(limit)
                if process.sentinel in readable:
                    raise InvalidInput(
                        "Training process exited before producing complete evidence."
                    )

        for _ in range(110):
            event = json.loads(frame(MAX_CONTROL))
            phase = event["phase"]
            if phase == "error":
                raise InvalidInput(event["detail"])
            if phase == "ready":
                return json.loads(frame(MAX_EVIDENCE)), frame(MAX_MODEL)
            if phase not in ("fitting", "evaluating", "epoch"):
                raise InvalidInput("Unexpected training worker event.")
            if phase in ("fitting", "evaluating"):
                record_event(
                    self.service,
                    job.run_id,
                    phase,
                    {
                        "fitting": "Fitting the configured recipe.",
                        "evaluating": "Computing evaluation evidence.",
                    }[phase],
                )
            with self.mutex:
                if phase == "epoch":
                    job.history.append(
                        {key: value for key, value in event.items() if key != "phase"}
                    )
                job.state = {**job.state, **event}
        raise InvalidInput("Training worker exceeded its event budget.")


async def read_config(request):
    if (
        request.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "application/json"
    ):
        raise InvalidInput("Training configuration requires application/json.")
    raw = bytearray()
    try:
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                if len(raw) + len(chunk) > MAX_CONTROL:
                    raise InvalidInput("Training configuration exceeds the Studio request budget.")
                raw.extend(chunk)
        text = raw.decode("utf-8")
        check_depth(text)
        return StudioConfig.model_validate(json.loads(text, object_pairs_hook=unique_fields))
    except (ValidationError, UnicodeError, ValueError, TimeoutError) as error:
        raise InvalidInput("Invalid training configuration.") from error


def mount_studio(app: FastAPI, studio: Studio):
    @app.get("/api/v1/studio/recipes", responses=json_responses(StudioRecipes))
    def recipes(task: str = "classification"):
        if task == "clustering":
            return {"enabled": studio.enabled, "task": task, "recipes": CLUSTERS}
        if task == "regression":
            return {"enabled": studio.enabled, "task": task, "recipes": REGRESSION_RECIPES}
        if task != "classification":
            raise InvalidInput("Unsupported Studio task.")
        return {"enabled": studio.enabled, "task": "classification", "recipes": RECIPES}

    @app.get(
        "/api/v1/studio/datasets/{version_id}/columns",
        responses=json_responses(StudioColumns, errors=(404, 409, 422, 500)),
    )
    def columns(version_id: str):
        with studio.read():
            version = studio.service.dataset_version(version_id)
            try:
                return {
                    "columns": header(csv_rows(_verified_bytes(studio.service, version, MAX_DATA)))
                }
            except (UnicodeError, csv.Error) as error:
                raise InvalidInput("Studio requires a well-formed UTF-8 CSV.") from error

    @app.post(
        "/api/v1/studio/jobs",
        status_code=202,
        responses=json_responses(StudioJob, status=202, errors=(404, 409, 422, 500), write=True),
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {"application/json": {"schema": StudioConfig.model_json_schema()}},
            }
        },
    )
    async def start(request: Request):
        config = await read_config(request)
        return await asyncio.to_thread(studio.start, config)

    @app.get(
        "/api/v1/studio/jobs/{operation}",
        responses=json_responses(StudioJob, errors=(404, 422, 500)),
    )
    def status(operation: UUID):
        return studio.status(operation)

    @app.post(
        "/api/v1/studio/jobs/{operation}/cancel",
        responses=json_responses(StudioJob, errors=(404, 422, 500), write=True),
    )
    def cancel(operation: UUID):
        return studio.cancel(operation)

    @app.get(
        "/api/v1/studio/jobs/{operation}/evaluation",
        responses=json_responses(
            StudioEvaluation | RegressionEvaluation | ClusterEvaluation, errors=(404, 409, 422, 500)
        ),
    )
    def evaluation(
        operation: UUID, row_index: int | None = None, expected_digest: str | None = None
    ):
        with studio.read():
            job = get_job(studio.service, operation)
            if job["status"] != "COMPLETED":
                raise Conflict("Evaluation is available after successful training.")
            from ml_workspace.studio_inference import NAME

            run = studio.service.run(
                job["run_id"], artifact_names=(EVIDENCE_NAME, "model.pkl", NAME)
            )
            artifacts = {entry["name"]: entry for entry in run["artifacts"]}
            if not {EVIDENCE_NAME, "model.pkl"} <= artifacts.keys():
                raise InvalidInput("Studio evidence is incomplete.")

            def with_export(record):
                if NAME in artifacts:
                    record["numerical_export_digest"] = artifacts[NAME]["digest"]
                return record

            if (
                expected_digest is not None
                and artifacts[EVIDENCE_NAME]["digest"] != expected_digest
            ):
                raise Conflict("Evaluation changed. Reload the Playground.")
            if run["parameters"].get("model") in ("ridge", "kmeans") or row_index is not None:
                from ml_workspace.studio_comparison import read_studio

                try:
                    return with_export(
                        read_studio(
                            studio.service,
                            run,
                            lambda entry, limit: _verified_bytes(studio.service, entry, limit),
                            row_index=row_index,
                        )[0]
                    )
                except (ValueError, KeyError, TypeError, OverflowError, csv.Error) as exc:
                    raise InvalidInput("Studio evidence did not verify.") from exc
            evidence = json.loads(
                _verified_bytes(studio.service, artifacts[EVIDENCE_NAME], MAX_EVIDENCE)
            )
            if (
                evidence.get("task") != "classification"
                or evidence["run_id"] != run["id"]
                or evidence["dataset_digest"] != run["dataset_version"]["digest"]
                or evidence["model_digest"] != artifacts["model.pkl"]["digest"]
                or evidence["metrics"] != run["metrics"]
            ):
                raise InvalidInput("Studio evaluation provenance did not verify.")
            return with_export(evidence)
