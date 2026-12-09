"""Validate Ollama NDJSON incrementally before recording measurements."""

import json

from ml_workspace.bounded_json import check_depth, unique_fields
from ml_workspace.llm_contracts import FRAME_BYTES, STREAM_BYTES

COUNTERS = {
    "eval_count": "output_tokens",
    "prompt_eval_count": "input_tokens",
    "eval_duration": "generation_ns",
    "prompt_eval_duration": "prompt_eval_ns",
    "total_duration": "runtime_total_ns",
    "load_duration": "model_load_ns",
}


def reject_constant(value):
    raise ValueError("Runtime sent a non-finite numeric constant.")


def read_generation(chunks, emit):
    pending = bytearray()
    size = 0
    terminal = None
    for chunk in chunks:
        size += len(chunk)
        if size > STREAM_BYTES:
            raise ValueError("Runtime response exceeds the stream limit.")
        lines = chunk.split(b"\n")
        for index, line in enumerate(lines):
            if len(pending) + len(line) > FRAME_BYTES:
                raise ValueError("Runtime response exceeds the frame limit.")
            pending.extend(line)
            if index == len(lines) - 1:
                break
            if not pending:
                continue
            if terminal is not None:
                raise ValueError("Runtime sent data after the terminal frame.")
            text = pending.decode("utf-8")
            check_depth(text)
            frame = json.loads(
                text, object_pairs_hook=unique_fields, parse_constant=reject_constant
            )
            pending.clear()
            if (
                not isinstance(frame, dict)
                or "error" in frame
                or type(frame.get("done")) is not bool
                or not isinstance(frame.get("response", ""), str)
            ):
                raise ValueError("Runtime returned an invalid generation frame.")
            if frame.get("response"):
                frame["response"].encode("utf-8")
                emit(frame["response"])
            if frame["done"]:
                terminal = frame
    if terminal is None or pending:
        raise ValueError("Runtime response has no complete terminal frame.")
    result = {}
    for source, name in COUNTERS.items():
        if source not in terminal:
            continue
        value = terminal[source]
        if type(value) is not int or not 0 <= value <= 2**53 - 1:
            raise ValueError("Runtime returned an invalid measurement.")
        result[name] = value
    if "output_tokens" in result and result.get("generation_ns", 0) > 0:
        result["tokens_per_second"] = result["output_tokens"] * 1e9 / result["generation_ns"]
    return result
