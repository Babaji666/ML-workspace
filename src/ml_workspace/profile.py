"""Stream basic statistics from an already validated CSV snapshot."""

import csv
import math
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ColumnProfile:
    missing: int = 0
    kind: str = "empty"
    constant_nonblank: bool = True
    first_value: str | None = None
    non_finite_count: int = 0
    finite_min: float | None = None
    finite_max: float | None = None

    def observe(self, value: str) -> None:
        if not value.strip():
            self.missing += 1
            return
        if self.first_value is None and self.constant_nonblank:
            self.first_value = value
        elif self.constant_nonblank and value != self.first_value:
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
            self.finite_min = number if self.finite_min is None else min(self.finite_min, number)
            self.finite_max = number if self.finite_max is None else max(self.finite_max, number)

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
        rows = 0
        for row in reader:
            rows += 1
            for profile, value in zip(profiles.values(), row, strict=True):
                profile.observe(value)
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
