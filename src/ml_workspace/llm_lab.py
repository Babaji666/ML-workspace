"""Local language-experiment streaming and lifecycle."""

import asyncio
import json
import logging
import threading
import time
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import Request
from fastapi.responses import JSONResponse, StreamingResponse

from ml_workspace.api_contracts import json_responses
from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.errors import Conflict, InvalidInput
from ml_workspace.llm_contracts import (
    BODY_BYTES,
    RUN_SECONDS,
    STREAM_BYTES,
    GenerateRequest,
    InspectionRequest,
    LabExperiment,
    LabHistory,
    LabInspection,
    LabModels,
    OfflineReadiness,
    encode,
    evaluate_answer,
    inspect_prompt,
    prompt_digest,
)
from ml_workspace.llm_journal import Journal
from ml_workspace.llm_offline import POLL_SECONDS, OfflineGuard, windows_snapshot
from ml_workspace.llm_ollama import Ollama
from ml_workspace.llm_records import SELECT, claim, details, history, pending, publish
from ml_workspace.llm_windows import stop

logger = logging.getLogger(__name__)


@dataclass
class Generation:
    operation: str
    cancelled: threading.Event = field(default_factory=threading.Event)
    expired: threading.Event = field(default_factory=threading.Event)
    done: threading.Event = field(default_factory=threading.Event)
    network_lock: threading.Lock = field(default_factory=threading.Lock)
    network_detected_ns: int | None = None
    network_changed: threading.Event = field(default_factory=threading.Event)
    offline_token: str | None = None
    events: list[bytes] = field(default_factory=list)
    thread: threading.Thread | None = None


class Laboratory:
    def __init__(self, service, local_port):
        self.service = service
        self.local_port = local_port
        self.active = None
        self.lock = threading.Lock()
        self.runtime = Ollama()
        self.offline = OfflineGuard(windows_snapshot)

    def verify_offline(self):
        with self.lock:
            if not self.local_port or not getattr(self.runtime, "offline_enabled", False):
                raise Conflict("Offline generation is unavailable on this server.")
            if self.active is not None:
                raise Conflict("An experiment is active. Wait for the owned runtime to exit.")
            with self.service.database.connect(read_only=True) as db:
                if pending(db):
                    raise Conflict("Recovery required. Owned runtime termination is unconfirmed.")
            try:
                return {"token": self.offline.arm()}
            except RuntimeError as error:
                raise Conflict(str(error)) from error

    def recover(self):
        with self.service.database.connect(read_only=True) as db:
            jobs = db.execute(SELECT + " WHERE r.status='RUNNING'").fetchmany(2)
        for row in jobs:
            try:
                if self.runtime.exited(row["id"]):
                    journal = Journal(self.service, row["id"])
                    publish(
                        self.service,
                        row["id"],
                        "interrupted",
                        {
                            "cases": journal.recovered(),
                            "detail": "Workspace restarted and the runtime tree has exited.",
                        },
                    )
                    journal.remove()
            except (OSError, ValueError):
                logger.exception("Language runtime recovery is unconfirmed.")

    def start(self, request, token=None):
        offline = getattr(self.runtime, "offline_enabled", False)
        if self.local_port is None or (not offline and not self.runtime.available):
            raise Conflict("Live generation requires a qualified dedicated local runtime.")
        operation = request.operation_id.hex
        with self.lock:
            if offline:
                try:
                    self.offline.check(token, for_start=True)
                except RuntimeError as error:
                    raise Conflict(str(error)) from error
            if self.active is not None:
                if self.active.operation == operation:
                    claim(self.service, request)
                    return {"id": operation, "state": "running"}
                raise Conflict("Local generation is busy. Retry after the process tree exits.")
            if not claim(self.service, request):
                return self.status(operation)
            job = Generation(operation, offline_token=token if offline else None)
            self.active = job
            job.thread = threading.Thread(target=self.execute, args=(job, request), daemon=True)
            job.thread.start()
            return {"id": operation, "state": "running"}

    def status(self, operation):
        job = self.active
        if job and job.operation == operation:
            return {
                "id": operation,
                "state": "network_terminating"
                if job.network_changed.is_set()
                else "cancelling"
                if job.cancelled.is_set()
                else "running",
            }
        return details(self.service, operation)

    def cancel(self, operation):
        with self.lock:
            if self.active and self.active.operation == operation:
                self.active.cancelled.set()
                self.terminate(operation)
        return self.status(operation)

    def terminate(self, operation):
        method = getattr(self.runtime, "stop", stop)
        method(operation)

    def shutdown(self):
        job = self.active
        if job:
            self.cancel(job.operation)
            job.thread.join()
        self.offline.close()

    def execute(self, job, request):
        state = "failed"
        identity = None
        cases = []
        output_bytes = 0
        journal = Journal(self.service, job.operation)
        deadline = time.monotonic() + RUN_SECONDS
        timer = threading.Timer(RUN_SECONDS, self.expire, args=(job,))
        timer.start()
        started = time.monotonic()
        monitor_done = threading.Event()
        monitor = None
        if job.offline_token is not None:
            monitor = threading.Thread(
                target=self.monitor_network, args=(job, monitor_done), daemon=True
            )
            monitor.start()
        try:
            self.check_network(job)
            options = {}
            if job.offline_token is not None:

                def verify_launch():
                    self.check_network(job)
                    self.check_lifetime(job, deadline)

                options = {"offline": True, "verify_launch": verify_launch}
            with self.runtime.open(job.operation, request, job.cancelled, **options) as session:
                identity = session.identity()
                for index, case in enumerate(request.inputs()):
                    self.check_lifetime(job, deadline)
                    result = {
                        "index": index,
                        "prompt_digest": prompt_digest(case.system, case.prompt),
                        "output": "",
                        "state": "partial",
                        "has_reference": case.reference is not None,
                    }
                    cases.append(result)
                    pieces = []
                    first_text = None
                    started_case = time.monotonic()

                    def emit(fragment):
                        nonlocal output_bytes, first_text
                        self.check_lifetime(job, deadline)
                        frame = encode({"case": index, "text": fragment}) + b"\n"
                        output_bytes += len(frame)
                        if output_bytes > STREAM_BYTES or len(job.events) >= 8192:
                            raise ValueError("Generation exceeds its aggregate stream budget.")
                        pieces.append(fragment)
                        if first_text is None:
                            first_text = time.monotonic() - started_case
                        journal.append(frame)
                        job.events.append(frame)

                    try:
                        if session.identity() != identity:
                            raise ValueError("Runtime identity changed before execution.")
                        self.check_network(job)
                        self.check_lifetime(job, deadline)
                        metrics, options = session.generate(case.system, case.prompt, emit)
                        if session.identity() != identity:
                            raise ValueError("Runtime identity changed during execution.")
                        self.check_lifetime(job, deadline)
                        result.update(
                            {
                                "state": "completed",
                                "measurements": metrics,
                                "effective": options,
                                "first_text_ms": first_text * 1000
                                if first_text is not None
                                else None,
                                "elapsed_ms": (time.monotonic() - started_case) * 1000,
                            }
                        )
                    finally:
                        result["output"] = "".join(pieces)
                    if case.reference is not None:
                        result["evaluation"] = evaluate_answer(result["output"], case.reference)
            self.check_lifetime(job, deadline)
            state = "completed"
        except Exception as error:
            logger.info("Language generation stopped (%s).", type(error).__name__)
            state = (
                "deadline"
                if job.expired.is_set()
                else "cancelled"
                if job.cancelled.is_set()
                else "failed"
            )
        finally:
            timer.cancel()
            timer.join()
            monitor_done.set()
            if monitor is not None:
                monitor.join()
            with self.lock:
                try:
                    if state == "completed":
                        try:
                            self.check_network(job)
                        except RuntimeError:
                            state = "network_interrupted"
                    if job.network_changed.is_set():
                        state = "network_interrupted"
                    elif job.expired.is_set() or time.monotonic() >= deadline:
                        state = "deadline"
                    elif job.cancelled.is_set():
                        state = "cancelled"
                    if self.runtime.exited(job.operation):
                        confirmed_exit_ns = time.monotonic_ns()
                        interruption = {}
                        if job.network_detected_ns is not None:
                            interruption = {
                                "offline_interruption": {
                                    "detected_monotonic_ns": job.network_detected_ns,
                                    "exit_confirmed_monotonic_ns": confirmed_exit_ns,
                                }
                            }
                        intended = sum(case.reference is not None for case in request.inputs())
                        evaluated = [case["evaluation"] for case in cases if "evaluation" in case]
                        publish(
                            self.service,
                            job.operation,
                            state,
                            {
                                **interruption,
                                "identity": identity,
                                "cases": cases,
                                "dataset_digest": details(self.service, job.operation)[
                                    "configuration"
                                ]["dataset_digest"],
                                "elapsed_ms": (time.monotonic() - started) * 1000,
                                "evaluation": {
                                    "references": intended,
                                    "evaluated": len(evaluated),
                                    "exact_matches": sum(result["exact"] for result in evaluated),
                                    "normalized_matches": sum(
                                        result["normalized"] for result in evaluated
                                    ),
                                },
                            },
                        )
                        journal.remove()
                except Exception:
                    logger.exception("Language-generation publication did not finish.")
                finally:
                    if job.offline_token is not None:
                        self.offline.revoke(job.offline_token)
                    job.done.set()
                    self.active = None

    def check_network(self, job):
        if job.offline_token is None:
            return
        try:
            self.offline.check(job.offline_token)
        except RuntimeError:
            with job.network_lock:
                if not job.network_changed.is_set():
                    job.network_detected_ns = time.monotonic_ns()
                    job.network_changed.set()
                job.cancelled.set()
            self.terminate(job.operation)
            raise

    def monitor_network(self, job, done):
        while not done.wait(POLL_SECONDS):
            try:
                self.check_network(job)
            except RuntimeError:
                return

    def expire(self, job):
        job.expired.set()
        self.terminate(job.operation)

    @staticmethod
    def check_lifetime(job, deadline):
        if job.cancelled.is_set() or job.expired.is_set() or time.monotonic() >= deadline:
            raise TimeoutError("Local generation stopped.")

    async def stream(self, request, job):
        offset = 0
        reported_network_change = False
        while True:
            if await request.is_disconnected():
                return  # An observing tab can reconnect without cancelling computation.
            frames = job.events[offset:]
            for frame in frames:
                yield frame
            offset += len(frames)
            if job.network_changed.is_set() and not reported_network_change:
                yield encode({"state": "network_terminating"}) + b"\n"
                reported_network_change = True
            if job.done.is_set() and offset == len(job.events):
                yield encode({"terminal": True}) + b"\n"
                return
            await asyncio.sleep(0.05)


async def body(request: Request, contract):
    if request.headers.get("content-type", "").partition(";")[0].lower() != "application/json":
        raise InvalidInput("Use an application/json request body.")
    pending = bytearray()
    try:
        async with asyncio.timeout(5):
            async for data in request.stream():
                if len(pending) + len(data) > BODY_BYTES:
                    raise ValueError("Input exceeds the request limit.")
                pending.extend(data)
        text = pending.decode("utf-8")
        check_depth(text)
        return contract.model_validate(json.loads(text, object_pairs_hook=unique_fields))
    except (ValueError, TimeoutError) as error:
        raise InvalidInput("Invalid language experiment request.") from error


def request_schema(contract):
    schema = contract.model_json_schema()
    # Inline the single nested request type so OpenAPI has no dangling definitions.
    if "$defs" in schema:
        case = schema.pop("$defs")["PromptCase"]
        schema["properties"]["cases"]["items"] = case
    return {"requestBody": {"required": True, "content": {"application/json": {"schema": schema}}}}


def mount_lab(app, lab):
    @app.get("/api/v1/lab/models", responses=json_responses(LabModels))
    def models():
        return {
            "enabled": lab.local_port is not None and lab.runtime.available,
            "models": lab.runtime.discover(),
            **(
                {"offline_verification_required": True}
                if getattr(lab.runtime, "offline_enabled", False)
                else {}
            ),
        }

    @app.post(
        "/api/v1/lab/offline/verify",
        responses=json_responses(OfflineReadiness, errors=(403, 409), write=True),
    )
    def verify_offline():
        return JSONResponse(lab.verify_offline(), headers={"Cache-Control": "no-store"})

    @app.post(
        "/api/v1/lab/inspect",
        responses=json_responses(LabInspection, errors=(403, 422), write=True),
        openapi_extra=request_schema(InspectionRequest),
    )
    async def inspect(request: Request):
        value = await body(request, InspectionRequest)
        try:
            return {"matches": inspect_prompt(value.system, value.prompt), "advisory": True}
        except ValueError as error:
            raise InvalidInput("Prompt exceeds the inspection limit.") from error

    @app.post(
        "/api/v1/lab/experiments",
        status_code=202,
        responses=json_responses(LabExperiment, status=202, errors=(403, 409, 422), write=True),
        openapi_extra=request_schema(GenerateRequest),
    )
    async def start(request: Request):
        value = await body(request, GenerateRequest)
        return await asyncio.to_thread(lab.start, value, request.headers.get("X-MLW-Offline"))

    @app.get("/api/v1/lab/experiments", responses=json_responses(LabHistory, errors=(422,)))
    def list_experiments(limit: int = 20, offset: int = 0):
        if not 1 <= limit <= 50 or not 0 <= offset <= 100_000:
            raise InvalidInput("Invalid experiment page.")
        return history(lab.service, limit, offset)

    @app.get(
        "/api/v1/lab/experiments/{operation}",
        responses=json_responses(LabExperiment, errors=(404, 422, 500)),
    )
    def status(operation: UUID):
        return lab.status(operation.hex)

    @app.post(
        "/api/v1/lab/experiments/{operation}/cancel",
        responses=json_responses(LabExperiment, errors=(403, 404, 422), write=True),
    )
    def cancel(operation: UUID):
        return lab.cancel(operation.hex)

    @app.get(
        "/api/v1/lab/experiments/{operation}/stream",
        response_class=StreamingResponse,
        responses={
            200: {
                "description": "Bounded newline-delimited generation frames.",
                "content": {"application/x-ndjson": {"schema": {"type": "string"}}},
            },
            409: json_responses(LabExperiment, errors=(409,))[409],
        },
    )
    async def stream(request: Request, operation: UUID):
        job = lab.active
        if job is None or job.operation != operation.hex:
            raise Conflict("Generation stream is closed. Open the saved experiment.")
        return StreamingResponse(
            lab.stream(request, job),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store"},
        )
