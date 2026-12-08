"""Private, bounded record format for the inactive dataset profile worker."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from collections.abc import Iterator
from typing import BinaryIO

FRAME = 64 * 1024
# A 131,072-character CSV field may expand to six JSON bytes per character.
MAX_RECORD = 6 * 131_072 + 1024
LENGTH = struct.Struct(">I")
SUMMARY_KEYS = (
    "missing_cells",
    "total_cells",
    "columns_with_missing",
    "constant_columns",
    "all_blank_columns",
    "non_finite_cells",
)
COLUMN_KEYS = (
    "missing",
    "type",
    "constant_nonblank",
    "non_finite_count",
    "finite_min",
    "finite_max",
)


class WorkerIntegrityError(RuntimeError):
    """A candidate worker could not prove the requested profile's integrity."""


def json_bytes(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def profile_records(result: dict) -> Iterator[bytes]:
    yield json_bytes([result["rows"], result["column_count"], result["summary"]])
    for name, column in result["columns"].items():
        yield json_bytes([name, column])


def write_spill(stream: BinaryIO, result: dict, maximum: int) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    for record in profile_records(result):
        if len(record) > MAX_RECORD:
            raise WorkerIntegrityError("Profile column exceeded its encoded field bound.")
        frame = LENGTH.pack(len(record)) + record
        size += len(frame)
        if size > maximum:
            raise WorkerIntegrityError("Profile exceeds its reserved spill size.")
        stream.write(frame)
        digest.update(frame)
    stream.flush()
    return size, digest.hexdigest()


def stream_profile(
    stream: BinaryIO, count: int, expected_names: tuple[str, ...]
) -> Iterator[bytes]:
    """Decode bounded records, enforce exact shape and reconstruct the public JSON body."""
    stream.seek(0)
    header = _read_record(stream)
    if (
        type(header) is not list
        or len(header) != 3
        or not _count(header[0])
        or type(header[1]) is not int
        or header[1] != count
        or type(header[2]) is not dict
        or tuple(header[2]) != SUMMARY_KEYS
        or not all(_count(value) for value in header[2].values())
    ):
        raise WorkerIntegrityError("Profile spill has an invalid summary.")
    rows, columns, summary = header
    totals = [0, rows * columns, 0, 0, 0, 0]
    yield (
        b'{"rows":'
        + str(rows).encode()
        + b',"column_count":'
        + str(columns).encode()
        + b',"columns":{'
    )
    for index, name in enumerate(expected_names):
        record = _read_record(stream)
        if type(record) is not list or len(record) != 2 or record[0] != name:
            raise WorkerIntegrityError("Profile spill contains an invalid or out-of-order column.")
        column = record[1]
        _verify_column(column, rows)
        missing, kind, constant, non_finite, _, _ = column.values()
        totals[0] += missing
        totals[2] += missing > 0
        totals[3] += constant
        totals[4] += kind == "empty"
        totals[5] += non_finite
        prefix = b"," if index else b""
        yield prefix + json_bytes(name) + b":" + json_bytes(column)
    if stream.read(1) or list(summary.values()) != totals:
        raise WorkerIntegrityError("Profile spill does not reconcile with its column records.")
    yield b'},"summary":' + json_bytes(summary) + b"}"


def verify_spill(
    stream: BinaryIO,
    *,
    declared_size: int,
    declared_digest: str,
    maximum: int,
    names: tuple[str, ...],
) -> int:
    if type(declared_size) is not int or not 0 < declared_size <= maximum:
        raise WorkerIntegrityError("Profile completion reported an invalid spill size.")
    stream.seek(0)
    size = 0
    digest = hashlib.sha256()
    while block := stream.read(FRAME):
        size += len(block)
        if size > declared_size:
            raise WorkerIntegrityError("Profile spill exceeded its reported size.")
        digest.update(block)
    if size != declared_size or digest.hexdigest() != declared_digest:
        raise WorkerIntegrityError("Profile spill length or digest did not match.")
    return sum(len(chunk) for chunk in stream_profile(stream, len(names), names))


def _count(value) -> bool:
    return type(value) is int and 0 <= value < 2**63


def _read_record(stream: BinaryIO):
    marker = stream.read(LENGTH.size)
    if len(marker) != LENGTH.size:
        raise WorkerIntegrityError("Profile spill record is truncated.")
    length = LENGTH.unpack(marker)[0]
    if not 0 < length <= MAX_RECORD:
        raise WorkerIntegrityError("Profile spill record exceeded its frame bound.")
    payload = stream.read(length)
    if len(payload) != length:
        raise WorkerIntegrityError("Profile spill payload is truncated.")
    try:
        value = json.loads(payload)
        if json_bytes(value) == payload:
            return value
    except (ValueError, TypeError, RecursionError, UnicodeError):
        pass
    raise WorkerIntegrityError("Profile spill record is malformed.")


def _verify_column(column, rows: int) -> None:
    if type(column) is not dict or tuple(column) != COLUMN_KEYS:
        raise WorkerIntegrityError("Profile column has an invalid shape.")
    missing, kind, constant, non_finite, low, high = column.values()
    finite_extrema = (
        type(low) is float
        and type(high) is float
        and math.isfinite(low)
        and math.isfinite(high)
        and low <= high
    )
    null_extrema = low is None and high is None
    if (
        kind not in ("empty", "numeric", "text")
        or type(constant) is not bool
        or not _count(missing)
        or not _count(non_finite)
        or missing + non_finite > rows
        or (kind == "empty" and (missing != rows or constant or not null_extrema))
        or (kind == "text" and (missing == rows or not null_extrema))
        or (
            kind == "numeric"
            and (
                missing == rows
                or not (finite_extrema if missing + non_finite < rows else null_extrema)
            )
        )
    ):
        raise WorkerIntegrityError("Profile column values did not reconcile.")
