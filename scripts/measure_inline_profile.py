"""Measure whether eliminating per-cell Python calls helps the exact CSV profile."""

import csv
import hashlib
import json
import math
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import CAP, emit, write_fixture
from measure_profile_transport import digest_file
from qualify_scheduling import conditions

from ml_workspace.errors import InvalidInput
from ml_workspace.profile import ColumnProfile, profile_csv
from ml_workspace.storage import BlobStore


def inline(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        profiles = {name: ColumnProfile() for name in next(reader)}
        states = tuple(profiles.values())
        rows = 0
        for row in reader:
            rows += 1
            for column, value in zip(states, row, strict=True):
                if not value or value.isspace():
                    column.missing += 1
                    continue
                if column.constant_nonblank:
                    if column.first_value is None:
                        column.first_value = value
                    elif value != column.first_value:
                        column.constant_nonblank = False
                        column.first_value = None
                try:
                    number = float(value)
                except ValueError:
                    column.kind = "text"
                    continue
                if column.kind == "empty":
                    column.kind = "numeric"
                if not math.isfinite(number):
                    column.non_finite_count += 1
                elif column.kind == "numeric":
                    if column.finite_min is None or number < column.finite_min:
                        column.finite_min = number
                    if column.finite_max is None or number > column.finite_max:
                        column.finite_max = number
    columns = {name: record.result() for name, record in profiles.items()}
    return {
        "rows": rows,
        "column_count": len(columns),
        "columns": columns,
        "summary": {
            "missing_cells": sum(column["missing"] for column in columns.values()),
            "total_cells": rows * len(columns),
            "columns_with_missing": sum(column["missing"] > 0 for column in columns.values()),
            "constant_columns": sum(column["constant_nonblank"] for column in columns.values()),
            "all_blank_columns": sum(column["type"] == "empty" for column in columns.values()),
            "non_finite_cells": sum(column["non_finite_count"] for column in columns.values()),
        },
    }


def edge_fixture(path):
    cases = [
        "-0",
        "0.0",
        "-0.0",
        "-1e-999",
        "5e-324",
        "-5e-324",
        "1.7976931348623157e308",
        "1.0000000000000002",
        "١٢.٥",
        "1_000",
        "NaN",
        "+inf",
        "",
        "\u2003",
        "\u00a0",
        'quoted "text"\nwith a comma,',
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case", "before_text", "after_text", "float_ties", "constant"])
        writer.writerows(
            (
                value,
                "mixed" if i == 0 else value,
                "mixed" if i == 15 else value,
                ["-0", "0"][i % 2],
                " 12 ",
            )
            for i, value in enumerate(cases)
        )


def measure(name, path, expected, variants):
    hashes = set()
    for function in variants:
        started = time.perf_counter()
        cpu = time.process_time()
        if digest_file(path) != expected:
            raise AssertionError("Fixture digest changed")
        payload = json.dumps(function(path), separators=(",", ":"), allow_nan=False).encode()
        digest = hashlib.sha256(payload).hexdigest()
        hashes.add(digest)
        emit(
            event="inline_csv",
            fixture=name,
            variant=function.__name__,
            bytes=path.stat().st_size,
            wall_s=time.perf_counter() - started,
            cpu_s=time.process_time() - cpu,
            sha256=digest,
        )
    assert len(hashes) == 1, "Exact output differed"


def verify_late_invalid(root):
    path = root / "late-invalid.csv"
    fixture = write_fixture(path, 16 * 1024**2, "tall", damage="width")
    try:
        BlobStore._validate_csv(path)
    except InvalidInput:
        pass
    else:
        raise AssertionError("Malformed fixture passed the current import validator.")
    exceptions = []
    for function in (profile_csv, inline):
        assert digest_file(path) == fixture["sha256"]
        try:
            function(path)
        except ValueError as error:
            exceptions.append(str(error))
        else:
            raise AssertionError("Malformed input unexpectedly produced a profile.")
    assert exceptions[0] == exceptions[1]
    emit(event="inline_late_invalid", bytes=fixture["bytes"], message=exceptions[0])


if __name__ == "__main__":
    emit(event="inline_csv_environment", moment="start", conditions=conditions())
    with TemporaryDirectory(prefix="mlw-inline-csv-") as folder:
        root = Path(folder)
        edge = root / "edge.csv"
        edge_fixture(edge)
        measure("edge", edge, digest_file(edge), (profile_csv, inline))
        for name, size, shape in (("wide", 16 * 1024**2, "wide"), ("tall", CAP, "tall")):
            path = root / (name + ".csv")
            facts = write_fixture(path, size, shape)
            variants = (profile_csv, inline, inline, profile_csv)
            if name == "tall":
                variants += (profile_csv, inline)
            measure(name, path, facts["sha256"], variants)
        verify_late_invalid(root)
    emit(event="inline_csv_environment", moment="end", conditions=conditions())
