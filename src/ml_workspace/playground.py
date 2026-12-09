"""Admission, bounded transport and receipts for verified local inference."""

import asyncio
import hashlib
import json
import logging
import math
import re
import sqlite3
import threading

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect

from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.errors import IntegrityFailure, InvalidInput, NotFound
from ml_workspace.local_access import allowed_origin, local_authority, reject
from ml_workspace.playground_models import PreparedModel, inference_artifact_names, prepare_model
from ml_workspace.service import WorkspaceService

MAX_REQUEST_BYTES = 8192
UPLOAD_DEADLINE_SECONDS = 5
_MEDIA_TYPE = re.compile(r'application/json(?:\s*;\s*charset\s*=\s*(?:utf-8|"utf-8"))?', re.I)
_DIGEST = re.compile(r"[0-9a-f]{64}")
logger = logging.getLogger(__name__)


class PlaygroundError(Exception):
    def __init__(self, status: int, code: str, detail: str, **fields):
        super().__init__(detail)
        self.status = status
        self.payload = {"code": code, "detail": detail, **fields}


def _respond(payload: dict, status: int = 200, **headers) -> JSONResponse:
    return JSONResponse(
        payload, status_code=status, headers={"Cache-Control": "no-store", **headers}
    )


def _oversize() -> PlaygroundError:
    return PlaygroundError(
        413, "request_too_large", "Prediction requests are limited to 8,192 bytes."
    )


def _finite_number(token: str) -> float:
    if len(token) > 64:
        raise PlaygroundError(422, "invalid_input", "A feature number is too long.")
    value = float(token)
    if not math.isfinite(value):
        raise PlaygroundError(422, "invalid_input", "Feature numbers must be finite.")
    return value


def _reject_constant(_token: str) -> None:
    raise ValueError("Invalid JSON number")


async def _read_prediction(request: Request) -> dict:
    if (
        not _MEDIA_TYPE.fullmatch(request.headers.get("content-type", "").strip())
        or request.headers.get("content-encoding", "identity").lower() != "identity"
    ):
        raise PlaygroundError(415, "unsupported_media_type", "Use UTF-8 application/json.")
    length = request.headers.get("content-length")
    if length is not None:
        if not re.fullmatch(r"[0-9]+", length):
            raise PlaygroundError(400, "invalid_request", "Invalid request length.")
        digits = length.lstrip("0") or "0"
        if len(digits) > 4 or int(digits) > MAX_REQUEST_BYTES:
            raise _oversize()

    raw = bytearray()
    try:
        async with asyncio.timeout(UPLOAD_DEADLINE_SECONDS):
            async for chunk in request.stream():
                if len(raw) + len(chunk) > MAX_REQUEST_BYTES:
                    raise _oversize()
                raw.extend(chunk)
    except TimeoutError as error:
        raise PlaygroundError(408, "upload_timeout", "Prediction upload took too long.") from error
    except ClientDisconnect as error:
        raise PlaygroundError(
            400, "request_disconnected", "Prediction upload disconnected."
        ) from error

    try:
        text = raw.decode("utf-8")
        check_depth(text)
        payload = json.loads(
            text,
            object_pairs_hook=unique_fields,
            parse_int=_finite_number,
            parse_float=_finite_number,
            parse_constant=_reject_constant,
        )
    except (ValueError, RecursionError) as error:
        raise PlaygroundError(400, "invalid_json", "Expected one valid JSON object.") from error
    if (
        not isinstance(payload, dict)
        or set(payload) != {"expected_model_digest", "expected_evaluator_revision", "features"}
        or not isinstance(payload["expected_model_digest"], str)
        or not _DIGEST.fullmatch(payload["expected_model_digest"])
        or not isinstance(payload["expected_evaluator_revision"], str)
        or not 1 <= len(payload["expected_evaluator_revision"]) <= 128
        or not isinstance(payload["features"], dict)
    ):
        raise PlaygroundError(422, "invalid_input", "Prediction request fields are invalid.")
    return payload


def _prediction(run_id: str, model: PreparedModel, payload: dict) -> dict:
    if payload["expected_model_digest"] != model.digest:
        raise PlaygroundError(409, "model_changed", "Reload the playground to verify this model.")
    if payload["expected_evaluator_revision"] != model.revision:
        raise PlaygroundError(
            409, "evaluator_changed", "Reload the playground to verify the evaluator."
        )

    features = payload["features"]
    names = [feature.name for feature in model.features]
    if set(features) != set(names):
        raise PlaygroundError(422, "invalid_input", "Enter exactly the verified model features.")
    values = [features[name] for name in names]
    for name, value in zip(names, values, strict=True):
        if type(value) is not float:
            raise PlaygroundError(422, "invalid_input", "Enter a finite number.", field=name)

    try:
        output = model.predict(values)
    except InvalidInput as error:
        raise PlaygroundError(
            422, "invalid_input", "Feature value is outside the numerical input domain."
        ) from error

    ordered_hex = [value.hex() for value in values]
    canonical = json.dumps(ordered_hex, separators=(",", ":")).encode("utf-8")
    warnings = []
    for feature, value in zip(model.features, values, strict=True):
        if value < feature.training_min:
            warnings.append({"feature": feature.name, "direction": "below"})
        elif value > feature.training_max:
            warnings.append({"feature": feature.name, "direction": "above"})
    return {
        "kind": "computed_playground_prediction",
        "receipt": {
            "version": 1,
            "run_id": run_id,
            "model_reference": model.reference,
            "model_digest": model.digest,
            "evaluator_revision": model.revision,
            "inputs": [
                {"name": name, "binary64_hex": value}
                for name, value in zip(names, ordered_hex, strict=True)
            ],
            "input_sha256": hashlib.sha256(canonical).hexdigest(),
            **output,
        },
        "range_warnings": warnings,
        "persisted": False,
    }


class Playground:
    def __init__(self, service: WorkspaceService):
        self.service = service
        self.slots = threading.BoundedSemaphore(2)

    def _work(self, run_id: str, payload: dict | None, inspection=None) -> JSONResponse:
        try:
            if inspection is not None:
                return _respond(inspection())
            run = self.service.run(run_id, artifact_names=inference_artifact_names())
            model = prepare_model(self.service, run)
            if isinstance(model, str):
                if payload is not None:
                    raise PlaygroundError(
                        409, "inference_unavailable", "Inference is unavailable.", reason=model
                    )
                return _respond({"state": "unavailable", "run_id": run_id, "reason": model})
            return _respond(
                model.metadata(run_id) if payload is None else _prediction(run_id, model, payload)
            )
        except PlaygroundError as error:
            return _respond(error.payload, error.status)
        except NotFound as error:
            if inspection is not None:
                return _respond({"code": "evidence_not_found", "detail": str(error)}, 404)
            return _respond({"code": "run_not_found", "detail": "Run not found."}, 404)
        except (IntegrityFailure, InvalidInput, UnicodeError):
            return _respond(
                {"code": "invalid_evidence", "detail": "Model evidence could not be verified."}, 500
            )
        except (OSError, sqlite3.Error):
            logger.exception("Playground storage operation failed.")
            return _respond(
                {"code": "storage_error", "detail": "Workspace storage operation failed."}, 500
            )
        finally:
            self.slots.release()

    async def request(
        self, request: Request, run_id: str, local_port: int | None, *, inspection=None
    ) -> JSONResponse:
        if not local_authority(request, local_port) or not allowed_origin(
            request, check_referer=request.method == "POST"
        ):
            return reject(request, "local_request_required", "Use the same local workspace origin.")
        if not self.slots.acquire(blocking=False):
            return _respond(
                {"code": "busy", "detail": "Both playground slots are busy."},
                429,
                **{"Retry-After": "1"},
            )
        handed_off = False
        try:
            payload = await _read_prediction(request) if request.method == "POST" else None
            future = asyncio.get_running_loop().run_in_executor(
                None, self._work, run_id, payload, inspection
            )
            # The worker owns admission from here, including if the caller stops waiting.
            handed_off = True
            return await asyncio.shield(future)
        except PlaygroundError as error:
            return _respond(error.payload, error.status)
        finally:
            if not handed_off:
                self.slots.release()
