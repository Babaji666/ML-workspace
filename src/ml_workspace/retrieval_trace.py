"""Opt-in trace export and strict replay of authorized evidence selections."""

import json
import math
from collections.abc import Mapping
from pathlib import Path

from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.intelligence import fingerprint
from ml_workspace.retrieval import Packet, Request, SourceChanged, retrieve

MAX_TRACE_BYTES = 48 * 1024


class TraceMismatch(ValueError):
    pass


def _decision(packet):
    return {
        "packet": packet.identity,
        "routes": [[r.channel, r.state, [e.citation for e in r.items]] for r in packet.routes],
        "roles": [list(role) for role in packet.requirements.satisfied],
        "decision": packet.decision,
    }


def capture(
    request: Request,
    packet: Packet,
    *,
    build: str,
    configuration: str,
    enabled=False,
    timings: Mapping[str, float] | None = None,
    packing: Mapping[str, int] | None = None,
):
    if not enabled:
        return None
    if not (0 < len(build) <= 128 and 0 < len(configuration) <= 128):
        raise ValueError("Invalid build or configuration identity.")
    # Allow only known diagnostic keys, never arbitrary caller strings or content.
    timing_values = {
        phase: value
        for phase, value in (timings or {}).items()
        if phase in {"resolve", "structured", "lexical", "semantic", "validate", "pack"}
        and type(value) in (float, int)
        and math.isfinite(value)
        and value >= 0
    }
    packing_values = {
        key: value
        for key, value in (packing or {}).items()
        if key in {"tokens", "reserved", "mandatory", "included"}
        and type(value) is int
        and 0 <= value <= 32768
    }
    body = json.dumps(
        {
            "version": 1,
            "build": build,
            "configuration": configuration,
            "workspace": packet.workspace,
            "revision": packet.revision,
            "request": fingerprint(request.model_dump(mode="json")),
            "result": _decision(packet),
            "timings_ms": timing_values,
            "packing": packing_values,
        },
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    if len(body.encode("utf-8")) > MAX_TRACE_BYTES:
        raise ValueError("Retrieval trace exceeds export limit.")
    return body


def export(path: Path, trace: str | None):
    if trace is None:
        return
    data = trace.encode("utf-8")
    if len(data) > MAX_TRACE_BYTES:
        raise ValueError("Retrieval trace exceeds export limit.")
    with path.open("xb") as handle:
        handle.write(data)


def replay(trace, request, source, *, build, configuration, **options):
    """Require matching request, snapshot, configuration and ordered output."""
    if not isinstance(trace, str) or len(trace.encode("utf-8")) > MAX_TRACE_BYTES:
        raise TraceMismatch("Invalid retrieval trace.")
    try:
        check_depth(trace)
        data = json.loads(trace, object_pairs_hook=unique_fields)
    except ValueError as error:
        raise TraceMismatch("Invalid retrieval trace.") from error
    try:
        revision = source.revision()
    except SourceChanged as error:
        raise TraceMismatch("Trace source revision changed.") from error
    current = (
        1,
        build,
        configuration,
        source.workspace,
        revision,
        fingerprint(request.model_dump(mode="json")),
    )
    keys = ("version", "build", "configuration", "workspace", "revision", "request")
    if not isinstance(data, dict) or tuple(data.get(k) for k in keys) != current:
        raise TraceMismatch("Trace identity or revision does not match.")
    packet = retrieve(request, source, **options)
    if packet.revision != current[4] or data.get("result") != _decision(packet):
        raise TraceMismatch("Authorized evidence or retrieval decisions changed.")
    return packet
