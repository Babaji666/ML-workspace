"""Bounded model-free HTTP access to revision-bound intelligence packets."""

import asyncio
import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.build_identity import inventory, inventory_id
from ml_workspace.intelligence import SOURCES, Evidence, Query, fingerprint, reopen
from ml_workspace.retrieval import Packet, SourceChanged, retrieve
from ml_workspace.retrieval import Request as RetrievalRequest
from ml_workspace.retrieval_sources import workspace_retrieval
from ml_workspace.retrieval_trace import capture
from ml_workspace.scientific_explanations import scientific_selector

BODY_LIMIT = 8192
PACKET_LIMIT = 256 * 1024


class PacketRequest(RetrievalRequest):
    mode: Literal["auto", "structured", "lexical"] = "auto"
    offset: int = Field(0, ge=0, le=100000)
    roles: tuple[()] = ()


class PacketInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1]
    request: PacketRequest
    trace: StrictBool = False


class PacketReply(BaseModel):
    packet: Packet
    trace: str | None = None


async def read_packet(request: Request) -> PacketInput:
    body = bytearray()
    try:
        if request.headers.get("content-type", "").partition(";")[0].lower() != "application/json":
            raise ValueError
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                if len(body) + len(chunk) > BODY_LIMIT:
                    raise ValueError
                body.extend(chunk)
        raw = body.decode("utf-8")
        check_depth(raw)
        return PacketInput.model_validate(json.loads(raw, object_pairs_hook=unique_fields))
    except (ValueError, TimeoutError) as exc:
        raise HTTPException(422, "Invalid, unsupported or oversized evidence request.") from exc


def open_citation(service, index, citation, authorize=None) -> Evidence:
    fields = citation.split(".")
    if len(citation) > 384 or len(fields) != 4:
        raise HTTPException(404, "Unknown evidence.")
    if authorize is not None and fields[1] not in SOURCES:
        raise HTTPException(404, "Unknown evidence.")
    with workspace_retrieval(service, index, authorize=authorize) as source:
        try:
            revision = source.revision()
            if ".scientific." in citation:
                if not scientific_selector(source.workspace, citation) or authorize is not None:
                    raise HTTPException(404, "Unknown evidence.")
                item = source.scientific_citation(citation)
                if item is None:
                    raise HTTPException(409, "Evidence changed. Repeat the question.")
            else:
                try:
                    item = reopen(source.reader, citation)
                except HTTPException as exc:
                    if authorize is not None:
                        raise HTTPException(404, "Unknown evidence.") from exc
                    raise
            if not source.eligible(item, Query(q="inspect evidence"), ()):
                raise HTTPException(404, "Unknown evidence.")
            if source.revision() != revision:
                raise HTTPException(409, "Evidence changed. Repeat the question.")
            return item
        except SourceChanged as exc:
            raise HTTPException(409, "Evidence changed. Repeat the question.") from exc


def mount_packets(app, service, build):
    index = app.state.intelligence
    payload = PacketInput.model_json_schema()
    definitions = payload.pop("$defs")

    def inline_schema(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return inline_schema(definitions[node["$ref"].removeprefix("#/$defs/")])
            return {key: inline_schema(value) for key, value in node.items()}
        if isinstance(node, list):
            return [inline_schema(value) for value in node]
        return node

    schema = {
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": inline_schema(payload)}},
        }
    }
    configuration = fingerprint(["c4-packet-v1", "literal-fts", "verified-navigation-v1"])

    @app.post("/api/v1/intelligence/packet", response_model=PacketReply, openapi_extra=schema)
    def packet(value: Annotated[PacketInput, Depends(read_packet)]) -> Response:
        scope = getattr(app.state, "intelligence_authorize", None)
        request = value.request
        try:
            with workspace_retrieval(
                service, index, authorize=scope, durable_trace=value.trace
            ) as source:
                result = retrieve(
                    request,
                    source,
                    relationships=source.navigation,
                    verify_relationship=source.verify_navigation,
                )
                trace = None
                if value.trace:
                    if source.revision() != result.revision:
                        raise SourceChanged("Evidence changed during trace export.")
                    identity = (
                        build.get("backend_id") if build.get("verification") == "matched" else None
                    )
                    if identity is None:
                        identity = inventory_id(inventory(Path(__file__).parent, frontend=False))
                    trace = capture(
                        request, result, build=identity, configuration=configuration, enabled=True
                    )
                content = PacketReply(packet=result, trace=trace).model_dump_json().encode("utf-8")
                if result.revision and "stale" not in result.reasons:
                    if source.revision() != result.revision:
                        raise SourceChanged("Evidence changed during the response.")
        except (OSError, ValueError) as exc:
            raise HTTPException(409, "Evidence changed or the trace cannot be exported.") from exc
        if len(content) > PACKET_LIMIT:
            raise HTTPException(422, "Evidence packet exceeds its limit. Narrow the search.")
        return Response(
            content, media_type="application/json", headers={"Cache-Control": "no-store"}
        )
