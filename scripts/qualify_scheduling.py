"""Focused environment-matched scheduling rerun and checked baseline brackets."""

import argparse
import json
import shutil
import statistics
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import CAP, emit, upload, write_fixture
from measure_scheduling import EXPLORER, environment, operate, probe, run_cell, running

from ml_workspace.storage import BlobStore, Workspace


def conditions():
    ps = (
        "$zones=Get-CimInstance Win32_PerfFormattedData_Counters_ThermalZoneInformation;"
        "$cpu=Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor "
        "-Filter \"Name = '_Total'\";"
        "[pscustomobject]@{zones=@($zones | Select-Object Name,HighPrecisionTemperature);"
        "busy_percent=$cpu.PercentProcessorTime} | ConvertTo-Json -Depth 4 -Compress"
    )
    extra = json.loads(subprocess.check_output(["pwsh", "-NoProfile", "-Command", ps], text=True))
    return environment() | extra


def wait_for_start(reference):
    started = conditions()
    if reference is None:
        return started
    deadline = time.monotonic() + 65
    target = reference["zones"][0]["HighPrecisionTemperature"]
    while (
        started["battery"] != reference["battery"]
        or abs(started["zones"][0]["HighPrecisionTemperature"] - target) > 25
        or (started["busy_percent"] or 0) > 15
    ) and time.monotonic() < deadline:
        time.sleep(5)
        started = conditions()
    return started


def measure_matrix(fixture, logdir, focus):
    reference = None
    order = (
        ("current", "A1"),
        ("process", "P"),
        ("thread", "T"),
        ("admission", "B"),
        ("current", "A2"),
    )
    if focus:
        order = (("current", "A3"), ("process", "P2"))
    for mode, label in order:
        with TemporaryDirectory(prefix="mlw-r25-controlled-") as temp:
            root = Path(temp) / "copy"
            shutil.copytree(fixture, root, ignore=shutil.ignore_patterns(".serve.lock"))
            tall, short, invalid = (
                Path(temp) / f"{name}.csv" for name in ("tall", "short", "invalid")
            )
            fixtures = tuple(
                write_fixture(path, size, shape)
                for path, size, shape in (
                    (tall, CAP, "tall"),
                    (short, 10 << 20, "tall"),
                    (invalid, 1 << 20, "wide"),
                )
            )
            with running(root, mode, logdir / f"controlled-{label}.log") as client:
                versions = []
                for path, expected in zip((tall, short, invalid), fixtures, strict=True):
                    record = upload(client, path, "r25-controlled").raise_for_status().json()
                    assert record["digest"] == expected["sha256"]
                    versions.append(record)
                blob = BlobStore(Workspace.open(root)).path(versions[2]["digest"])
                with blob.open("r+b") as handle:
                    handle.write(b"Z")
                routes = [f"/api/v1/dataset-versions/{item['id']}/profile" for item in versions]
                small_result = operate(client, "profile", routes[1])
                assert small_result["status"] == 200
                for _ in range(5):
                    client.get(EXPLORER).raise_for_status()
                start = wait_for_start(reference)
                if reference is None:
                    reference = start
                emit(
                    event="controlled_start",
                    label=label,
                    mode=mode,
                    conditions=start,
                    reference=reference,
                    fixture=fixtures[0],
                )
                scenarios = (
                    "idle",
                    "one_profile",
                    "two_profiles",
                    "profile_import",
                    "failed",
                    "disconnect",
                )
                if label == "A2" or focus:
                    scenarios = ("idle", "two_profiles")
                for workload in scenarios:
                    emit(event="cell_start", label=label, mode=mode, scenario=workload)
                    run_cell(client, mode, workload, routes[0], tall, routes[1], routes[2])
                if focus:
                    emit(event="controlled_end", label=label, mode=mode, conditions=conditions())
                    continue
                solo = [operate(client, "profile", routes[0]) for _ in range(3)]
                assert {job["status"] for job in solo} == {200}
                assert len({job["response_hash"] for job in solo}) == 1
                emit(
                    event="controlled_tall",
                    label=label,
                    mode=mode,
                    median_ms=statistics.median(job["ms"] for job in solo),
                    samples=solo,
                    final_resources=probe(client)["memory"],
                )
                emit(event="controlled_end", label=label, mode=mode, conditions=conditions())
            time.sleep(3)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("workspace", type=Path)
    cli.add_argument("logs", type=Path)
    cli.add_argument("--focus", action="store_true")
    args = cli.parse_args()
    args.logs.mkdir(exist_ok=True)
    measure_matrix(args.workspace.resolve(), args.logs, args.focus)
