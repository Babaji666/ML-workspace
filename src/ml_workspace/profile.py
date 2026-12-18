"""Stream basic statistics from an already validated CSV snapshot."""

import csv
import math
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

from ml_workspace.errors import InvalidInput


@dataclass(slots=True)
class ColumnProfile:
    missing: int = 0
    kind: str = "empty"
    constant_nonblank: bool = True
    first_value: str | None = None
    non_finite_count: int = 0
    finite_min: float | None = None
    finite_max: float | None = None

    def observe(self, value: str) -> None:
        if not value or value.isspace():
            self.missing += 1
            return
        if self.constant_nonblank:
            if self.first_value is None:
                self.first_value = value
            elif value == self.first_value:
                # All nonblank spellings still match. Only the count can change.
                if self.non_finite_count:
                    self.non_finite_count += 1
                return
            else:
                self.constant_nonblank = False
                self.first_value = None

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
            # Strict comparisons retain the first representation when values tie (e.g. signed zero).
            if self.finite_min is None or number < self.finite_min:
                self.finite_min = number
            if self.finite_max is None or number > self.finite_max:
                self.finite_max = number

    def result(self) -> dict:
        return {
            "missing": self.missing,
            "type": self.kind,
            "constant_nonblank": self.constant_nonblank and self.kind != "empty",
            "non_finite_count": self.non_finite_count,
            "finite_min": self.finite_min if self.kind == "numeric" else None,
            "finite_max": self.finite_max if self.kind == "numeric" else None,
        }


def profile_csv(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        profiles = {name: ColumnProfile() for name in next(reader)}
        observe = tuple(profile.observe for profile in profiles.values())
        rows = 0
        for row in reader:
            rows += 1
            for record, value in zip(observe, row, strict=True):
                record(value)
    columns = {name: profile.result() for name, profile in profiles.items()}
    missing_cells = sum(column["missing"] for column in columns.values())
    return {
        "rows": rows,
        "column_count": len(columns),
        "columns": columns,
        "summary": {
            "missing_cells": missing_cells,
            "total_cells": rows * len(columns),
            "columns_with_missing": sum(column["missing"] > 0 for column in columns.values()),
            "constant_columns": sum(column["constant_nonblank"] for column in columns.values()),
            "all_blank_columns": sum(column["type"] == "empty" for column in columns.values()),
            "non_finite_cells": sum(column["non_finite_count"] for column in columns.values()),
        },
    }


def histogram_csv(path: Path, column: str, bins: int) -> dict:
    """Count finite observations with bounded memory. The final bin includes its upper edge."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        if column not in header:
            raise InvalidInput("The selected column does not exist in this snapshot.")
        index = header.index(column)
        profile = ColumnProfile()
        rows = 0
        for row in reader:
            profile.observe(row[index])
            rows += 1
        if profile.kind == "text":
            raise InvalidInput("Choose a numeric column to plot its distribution.")
        low, high = profile.finite_min, profile.finite_max
        count = rows - profile.missing - profile.non_finite_count
        edges, counts = [], []
        if low is not None and high is not None:
            if low == high:
                edges, counts = [low, high], [count]
            else:
                # Opposite-sign extremes can overflow high - low. Adjacent floats can
                # also produce duplicate edges, which would imply zero-width bins.
                edges = [low]
                for step in range(1, bins):
                    fraction = step / bins
                    boundary = (
                        low * (1 - fraction) + high * fraction
                        if low < 0 < high
                        else low + (high - low) * fraction
                    )
                    if edges[-1] < boundary < high:
                        edges.append(boundary)
                edges.append(high)
                counts = [0] * (len(edges) - 1)
                handle.seek(0)
                reader = csv.reader(handle)
                next(reader)
                for row in reader:
                    raw = row[index].strip()
                    if raw and math.isfinite(number := float(raw)):
                        bucket = min(bisect_right(edges, number) - 1, len(counts) - 1)
                        counts[bucket] += 1
    return {
        "column": column,
        "edges": edges,
        "counts": counts,
        "finite": count,
        "missing": profile.missing,
        "non_finite": profile.non_finite_count,
    }
