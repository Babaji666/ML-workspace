"""Attribute profile costs and compare exact observer variants on disposable CSVs."""

import argparse
import cProfile
import csv
import io
import json
import math
import pstats
import struct
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import CAP, emit, write_fixture
from measure_profile_transport import digest_file
from qualify_scheduling import conditions

from ml_workspace import profile
from ml_workspace.storage import BlobStore

BASE = profile.ColumnProfile.observe
LITERALS = {
    "-1": -1.0,
    "-0": -0.0,
    "-0.0": -0.0,
    "0": 0.0,
    "0.0": 0.0,
    "1": 1.0,
    "1.0": 1.0,
}
ASCII_INVALID_INITIALS = frozenset("abcdefghjklmopqrstuvwxyzABCDEFGHJKLMOPQRSTUVWXYZ")


def observer(self, value):
    if not value or value.isspace():
        self.missing += 1
        return
    if self.constant_nonblank:
        if self.first_value is None:
            self.first_value = value
        elif value != self.first_value:
            self.constant_nonblank = False
            self.first_value = None
    if value[0] in ASCII_INVALID_INITIALS:
        self.kind = "text"
        return
    number = LITERALS.get(value)
    if number is None:
        try:
            number = float(value)
        except ValueError:
            self.kind = "text"
            return
    if self.kind == "empty":
        self.kind = "numeric"
    if not math.isfinite(number):
        self.non_finite_count += 1
    elif self.kind == "numeric":
        if self.finite_min is None or number < self.finite_min:
            self.finite_min = number
        if self.finite_max is None or number > self.finite_max:
            self.finite_max = number


def cases(root):
    values = [
        "",
        " ",
        "\u2003",
        "-0",
        "0",
        "-0.0",
        "0.0",
        "1",
        "1.0",
        "-1",
        "NaN",
        "INF",
        "-Infinity",
        "+nan",
        "iNf",
        " indeterminate",
        "NaNd",
        " 3.4 ",
        ".25",
        "7e5",
        "1_000",
        "١٢.٥",
        "５",
        "\u2003+0.05",
        "0x1.0p-2",
        "nan(payload)",
        "1e-999",
        "-1e-999",
        "5e-324",
        "-5e-324",
        "1e9999",
        "1.7976931348623157e308",
        "1.0000000000000002",
        "3,401",
        'quoted "value"',
        "multi\nline",
        "M",
        "z",
        "\u00a0",
    ]
    for variant, sequence in enumerate((values, values[::-1], ["-0", "0"], ["0", "-0"])):
        a, b = profile.ColumnProfile(), profile.ColumnProfile()
        for value in sequence:
            BASE(a, value)
            observer(b, value)
            assert json.dumps(a.result()) == json.dumps(b.result())
        file = root / f"edge-{variant}.csv"
        with file.open("w", encoding="utf-8-sig", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(["case", "finite"])
            writer.writerows((value, str(index)) for index, value in enumerate(sequence))
        left = json.dumps(profile.profile_csv(file))
        hist = json.dumps(profile.histogram_csv(file, "finite", 12))
        try:
            profile.ColumnProfile.observe = observer
            assert json.dumps(profile.profile_csv(file)) == left
            assert json.dumps(profile.histogram_csv(file, "finite", 12)) == hist
        finally:
            profile.ColumnProfile.observe = BASE
        file.unlink()
    assert set(ASCII_INVALID_INITIALS) == set(
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    ) - set("nNiI")
    assert all(
        struct.pack("!d", val) == struct.pack("!d", float(tok)) for tok, val in LITERALS.items()
    )
    bad = root / "bad.csv"
    bad.write_text('a,b\n"unfinished,3', encoding="utf8")
    try:
        BlobStore._validate_csv(bad)
    except Exception as exc:
        assert type(exc).__name__ == "InvalidInput"
    else:
        raise AssertionError("malformed CSV accepted")
    emit(
        event="correctness",
        sequences=4,
        token_count=len(values),
        signed_zero=True,
        malformed_rejected=True,
    )


def row_only(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.reader(source)
        return sum(1 for _ in rows)


def measure(label, path, action):
    wall, cpu = time.perf_counter(), time.process_time()
    answer = action(path)
    emit(
        event="timing",
        label=label,
        bytes=path.stat().st_size,
        wall_s=time.perf_counter() - wall,
        cpu_s=time.process_time() - cpu,
    )
    return answer


def full(root):
    cases(root)
    equivalent = set()
    emit(event="environment", moment="start", conditions=conditions())
    near = root / "tall.csv"
    write_fixture(near, CAP, "tall")
    digest = measure("digest-only", near, digest_file)
    assert digest
    assert measure("csv-reader-only", near, row_only) > 1
    for label, function in (
        ("baseline", BASE),
        ("candidate", observer),
        ("candidate", observer),
        ("baseline", BASE),
        ("baseline", BASE),
        ("candidate", observer),
    ):
        try:
            profile.ColumnProfile.observe = function
            result = measure(label, near, profile.profile_csv)
            equivalent.add(json.dumps(result))
        finally:
            profile.ColumnProfile.observe = BASE
    assert len(equivalent) == 1
    micro = root / "micro.csv"
    write_fixture(micro, 8 * 1024**2, "tall")
    for label, function in (("baseline", BASE), ("candidate", observer)):
        tools = cProfile.Profile()
        try:
            profile.ColumnProfile.observe = function
            tools.runcall(profile.profile_csv, micro)
        finally:
            profile.ColumnProfile.observe = BASE
        output = io.StringIO()
        pstats.Stats(tools, stream=output).strip_dirs().sort_stats("tottime").print_stats(12)
        emit(event="cprofile", label=label, text=output.getvalue())
    emit(event="environment", moment="end", conditions=conditions())


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--edge-only", action="store_true")
    args = options.parse_args()
    with TemporaryDirectory(prefix="mlw-parse-cost-") as directory:
        (cases if args.edge_only else full)(Path(directory))
