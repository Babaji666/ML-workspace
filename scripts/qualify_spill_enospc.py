"""Verify partial spill cleanup on a small, private Linux tmpfs, never on a real drive."""

import argparse
import errno
import os
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory


def verify(root: Path):
    root = root.resolve()
    filesystems = [
        (fields[1], fields[2])
        for line in Path("/proc/mounts").read_text(encoding="utf-8").splitlines()
        if len(fields := line.split()) >= 3
    ]
    if (str(root), "tmpfs") not in filesystems:
        raise RuntimeError("Provide a dedicated tmpfs mount, not a normal directory.")
    capacity = os.statvfs(root)
    limit = capacity.f_blocks * capacity.f_frsize
    if not 64 * 1024 <= limit <= 256 * 1024:
        raise RuntimeError("The disposable filesystem must be between 64 and 256 KiB.")
    source = Path(__file__).resolve().parents[1] / "src/ml_workspace/profile_spill.py"
    write_spill = runpy.run_path(str(source))["write_spill"]

    # A legal-size single field expands to more bytes when JSON-escaped. This
    # produces a kernel ENOSPC within the tiny disposable mount.
    result = {
        "rows": 1,
        "column_count": 1,
        "summary": {
            "missing_cells": 0,
            "total_cells": 1,
            "columns_with_missing": 0,
            "constant_columns": 1,
            "all_blank_columns": 0,
            "non_finite_cells": 0,
        },
        "columns": {
            "\x01" * 131_072: {
                "missing": 0,
                "type": "numeric",
                "constant_nonblank": True,
                "non_finite_count": 0,
                "finite_min": 1.0,
                "finite_max": 1.0,
            }
        },
    }
    with TemporaryDirectory(dir=root) as directory:
        file = Path(directory) / "staged.profile"
        try:
            with file.open("xb") as output:
                write_spill(output, result, 2**20)
        except OSError as error:
            assert error.errno == errno.ENOSPC, error
            assert 0 < file.stat().st_size <= limit
            partial = file.stat().st_size
            print(f"Kernel ENOSPC verified on {limit} scratch bytes; partial {partial} bytes.")
        else:
            raise AssertionError("Private spill did not exhaust disposable tmpfs.")
        finally:
            file.unlink(missing_ok=True)
        assert not list(Path(directory).iterdir())
    print("Disposable volume is empty.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    verify(parser.parse_args().scratch)
