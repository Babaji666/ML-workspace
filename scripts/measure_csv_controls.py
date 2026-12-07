"""Profile CSV cell processing and verify upload size boundaries on disposable data."""

import argparse
import cProfile
import hashlib
import pstats
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import CAP, connection, emit, timed, upload, write_fixture

from ml_workspace.profile import profile_csv


def python_profile(path):
    output = []
    profiler = cProfile.Profile()
    result = profiler.runcall(profile_csv, path)
    stats = pstats.Stats(profiler)
    for (source, _, name), (primitive, total, self_time, cumulative, _) in stats.stats.items():
        output.append(
            {
                "source": Path(source).name,
                "name": name,
                "calls": total,
                "primitive": primitive,
                "self_s": self_time,
                "cumulative_s": cumulative,
            }
        )
    return result, sorted(output, key=lambda row: -row["self_s"])


def cell_processing(root):
    for label, row in (
        ("numeric", b"1.0,7548,2.5\r\n3.0,5,4.25\r\n"),
        ("mixed", b"1.0,text,2.5\r\n3.0,5,4.25\r\n"),
    ):
        path = root / (label + ".csv")
        data = b"x,description,y\r\n" + row * 200_000
        path.write_bytes(data)
        samples = [timed(lambda: profile_csv(path))[1] for _ in range(4)]
        result, functions = python_profile(path)
        emit(
            operation="python_cell_attribution",
            label=label,
            bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            rows=result["rows"],
            uninstrumented=samples,
            instrumented=functions,
        )


def upload_boundaries(client, workspace, root):
    path = root / "boundary.csv"
    fixture = write_fixture(path, CAP, "tall")
    assert fixture["bytes"] == CAP
    before = client.get("/api/v1/dataset-versions").json()["total"]
    response, latency = timed(lambda: upload(client, path, "boundary"))
    assert response.status_code == 201 or response.status_code == 200, response.text
    assert response.json()["digest"] == fixture["sha256"]
    emit(operation="size_boundary_upload", fixture=fixture, status=response.status_code, **latency)
    with path.open("ab") as handle:
        handle.write(b"x")
    assert path.stat().st_size == CAP + 1
    with path.open("rb") as handle:
        oversized = hashlib.file_digest(handle, "sha256").hexdigest()
    response, latency = timed(lambda: upload(client, path, "oversized"))
    assert response.status_code in (413, 422), response.text
    assert client.get("/api/v1/dataset-versions").json()["total"] == before + 1
    assert not list(workspace.rglob("upload-*"))
    emit(
        operation="size_boundary_upload",
        fixture={"bytes": CAP + 1, "sha256": oversized},
        status=response.status_code,
        temporary_files=[],
        **latency,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    args = cli.parse_args()
    with TemporaryDirectory(prefix="mlw-r1-csv-controls-") as temporary:
        root = Path(temporary)
        workspace = root / "copy"
        shutil.copytree(args.workspace, workspace, ignore=shutil.ignore_patterns(".serve.lock"))
        cell_processing(root)
        with connection(workspace, 18822, "loopback", False) as client:
            upload_boundaries(client, workspace, root)


if __name__ == "__main__":
    main()
