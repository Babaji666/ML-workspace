"""Stream basic statistics from an already validated CSV snapshot."""

import csv
from pathlib import Path


def profile_csv(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        columns = {name: {"missing": 0, "type": "empty"} for name in next(reader)}
        rows = 0
        for row in reader:
            rows += 1
            for column, value in zip(columns.values(), row, strict=True):
                if not value.strip():
                    column["missing"] += 1
                elif column["type"] != "text":
                    try:
                        float(value)
                        column["type"] = "numeric"
                    except ValueError:
                        column["type"] = "text"
    return {"rows": rows, "column_count": len(columns), "columns": columns}
