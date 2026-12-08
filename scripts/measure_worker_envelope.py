"""Measure the Windows profile prototype and its result-cap counterexample."""

import argparse
import hashlib
import multiprocessing
import os
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import CAP, emit, upload, write_fixture
from measure_scheduling import RESULT_CAP, operate, probe, run_cell, running
from qualify_scheduling import conditions


def crash():
    os._exit(37)


def worker_identity():
    import sys

    from ml_workspace import profile

    return os.getpid(), sys.executable, profile.__file__


def crash_check():
    context = multiprocessing.get_context("spawn")
    boot = time.perf_counter()
    with ProcessPoolExecutor(max_workers=1, mp_context=context) as pool:
        pid, python, source = pool.submit(worker_identity).result(timeout=20)
        cold_ms = (time.perf_counter() - boot) * 1000
        warm = time.perf_counter()
        assert pool.submit(worker_identity).result(timeout=10)[0] == pid
        warm_ms = (time.perf_counter() - warm) * 1000
        try:
            pool.submit(crash).result(timeout=15)
        except BrokenProcessPool:
            pass
        else:
            raise AssertionError("Unexpected successful result after worker exit.")
        assert pid not in {
            child.pid for child in multiprocessing.active_children() if child.is_alive()
        }
    with ProcessPoolExecutor(max_workers=1, mp_context=context) as replacement:
        recovered = replacement.submit(worker_identity).result(timeout=20)
        assert recovered[0] != pid and recovered[1:] == (python, source)
    process = context.Process(target=time.sleep, args=(60,))
    process.start()
    process.terminate()
    process.join(15)
    assert not process.is_alive() and process.exitcode not in (None, 0)
    emit(
        event="abnormal_exit",
        cold_ms=cold_ms,
        warm_ipc_ms=warm_ms,
        recovered=True,
        forced_worker_exit_code=process.exitcode,
        live_children=[child.pid for child in multiprocessing.active_children()],
    )


def workloads(source, logs, soak_seconds):
    reports = {}
    for mode in ("current", "process"):
        with TemporaryDirectory(prefix="mlw-r25b0-") as temporary:
            temporary = Path(temporary)
            workspace = temporary / "copy"
            shutil.copytree(source, workspace, ignore=shutil.ignore_patterns(".serve.lock"))
            wide = temporary / "wide.csv"
            tall = temporary / "tall.csv"
            small = temporary / "small.csv"
            many = temporary / "many.csv"
            fixtures = [
                write_fixture(wide, CAP, "wide"),
                write_fixture(tall, CAP, "tall"),
                write_fixture(small, 1 << 20, "tall"),
            ]
            headers = ",".join(f"measurement_{i:05}" for i in range(16000))
            many.write_text(headers + "\n" + ",".join(["1"] * 16000) + "\n", encoding="ascii")
            fixtures.append(
                {
                    "bytes": many.stat().st_size,
                    "sha256": hashlib.sha256(many.read_bytes()).hexdigest(),
                }
            )
            emit(event="environment", mode=mode, moment="start", conditions=conditions())
            with running(workspace, mode, logs / f"b0-{mode}.log") as client:
                routes = []
                for file, expected in zip((wide, tall, small, many), fixtures, strict=True):
                    version = upload(client, file, "r25b0").raise_for_status().json()
                    assert version["digest"] == expected["sha256"]
                    routes.append(f"/api/v1/dataset-versions/{version['id']}/profile")
                wide_run, tall_run, small_run, long_header_run = routes
                initial = time.perf_counter()
                a = client.get(wide_run).raise_for_status()
                cold_ms = (time.perf_counter() - initial) * 1000
                work = operate(client, "profile", wide_run)
                final = probe(client)
                reports[mode] = hashlib.sha256(a.content).hexdigest()
                assert work["response_hash"] == reports[mode]
                emit(
                    event="wide",
                    mode=mode,
                    fixture=fixtures[0],
                    result_bytes=len(a.content),
                    cold_ms=cold_ms,
                    warm=work,
                    phase=final["events"],
                    parent=final["memory"],
                )

                run_cell(client, mode, "two_profiles", wide_run, tall, small_run, "")
                alternate = temporary / "new-wide.csv"
                shutil.copyfile(wide, alternate)
                with alternate.open("r+b") as file:
                    file.write(b"x")  # same valid width, different immutable snapshot
                run_cell(client, mode, "profile_import", tall_run, alternate, small_run, "")
                trial = client.get(long_header_run)
                assert trial.status_code == (200 if mode == "current" else 500)
                assert (len(trial.content) > RESULT_CAP) if mode == "current" else True
                emit(
                    event="large_response",
                    mode=mode,
                    columns=16000,
                    status=trial.status_code,
                    input_bytes=fixtures[-1]["bytes"],
                    result_bytes=len(trial.content),
                    cap=RESULT_CAP,
                )
                if mode == "process":
                    deadline = time.monotonic() + soak_seconds
                    started = time.monotonic()
                    clean = 0
                    while time.monotonic() < deadline:
                        client.get("/__r25/status?reset=true").raise_for_status()
                        output = operate(client, "profile", small_run)
                        assert output["status"] == 200
                        current = probe(client)
                        assert not (current["active"] or current["admitted"] or current["staged"])
                        clean += 1
                        emit(
                            event="soak",
                            cycle=clean,
                            elapsed=time.monotonic() - started,
                            parent=current["memory"],
                            workers=current["events"],
                        )
                        time.sleep(min(8, max(0, deadline - time.monotonic())))
                    emit(event="soak_end", samples=clean, elapsed=time.monotonic() - started)
            emit(event="environment", mode=mode, moment="end", conditions=conditions())
    assert reports["current"] == reports["process"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("logs", type=Path)
    cli.add_argument("--seconds", type=int, default=180)
    args = cli.parse_args()
    crash_check()
    workloads(args.source.resolve(), args.logs, args.seconds)
