"""Measure the Wine example with disposable local workspaces."""

import argparse
import contextlib
import ctypes
import hashlib
import io
import json
import multiprocessing
import platform
import runpy
import socket
import statistics
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from importlib.metadata import distributions
from pathlib import Path
from unittest.mock import patch

import httpx
import uvicorn
from sklearn.pipeline import Pipeline
from starlette.applications import Starlette
from starlette.routing import Mount

from ml_workspace import Client
from ml_workspace.api import create_app
from ml_workspace.storage import Workspace

MIB = 1024**2


def inside(root, path):
    path = path.resolve()
    if not path.is_relative_to(root.resolve()) or any(
        part.casefold() == ".ml-workspace" for part in path.parts
    ):
        raise ValueError("Workspace and scratch paths must stay inside the benchmark directory.")
    return path


def workspace_app(root, name, port=None):
    directory = inside(root, root / name / "workspace")
    return create_app(Workspace.initialize(directory).root, local_port=port)


def serve(root, names, ready):
    with contextlib.ExitStack() as sockets, ready:
        while True:
            listener = sockets.enter_context(socket.socket())
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            if port != 8000:
                break
        routes = [Mount("/" + name, app=workspace_app(root, name, port)) for name in names]
        listener.listen()
        ready.send(port)
        config = uvicorn.Config(Starlette(routes=routes), lifespan="off", log_level="error")
        uvicorn.Server(config).run(sockets=[listener])


@contextlib.contextmanager
def local_api(root, names):
    ctx = multiprocessing.get_context("spawn")
    receiver, sender = ctx.Pipe(duplex=False)
    process = ctx.Process(target=serve, args=(root, names, sender))
    process.start()
    sender.close()
    try:
        if not receiver.poll(60):
            raise RuntimeError("Benchmark server did not bind a loopback port.")
        port = receiver.recv()
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 30
        with httpx.Client(timeout=1, trust_env=False) as http:
            while True:
                try:
                    response = http.get(f"{base}/{names[0]}/api/v1/health")
                    response.raise_for_status()
                    break
                except httpx.TransportError:
                    if not process.is_alive() or time.monotonic() >= deadline:
                        raise RuntimeError("Benchmark API did not become ready.") from None
                    time.sleep(0.02)

        def connect(name):
            return Client(f"{base}/{name}")

        yield connect
    finally:
        receiver.close()
        if process.is_alive():
            process.terminate()
        process.join(5)
        if process.is_alive():
            process.kill()
            process.join()
        process.close()


class OfflineClient:
    def ingest_csv(self, path, name):
        self.csv = path.read_bytes()
        return {"id": "offline", "digest": hashlib.sha256(self.csv).hexdigest()}

    def dataset_bytes(self, version_id):
        return self.csv

    @contextlib.contextmanager
    def tracked_run(self, version_id, experiment):
        yield "offline"

    def log_message(self, *args, **kwargs):
        pass

    def log_values(self, *args, **kwargs):
        pass

    def log_artifact(self, *args, **kwargs):
        pass


def timed_call(call):
    start = time.perf_counter_ns()
    value = call()
    return (time.perf_counter_ns() - start) / 1_000_000, value


def training_trial(train, client, folder):
    fit_ms = []
    fit = Pipeline.fit

    def timed_fit(*args, **kwargs):
        elapsed, result = timed_call(lambda: fit(*args, **kwargs))
        fit_ms.append(elapsed)
        return result

    with patch.object(Pipeline, "fit", timed_fit), contextlib.redirect_stdout(io.StringIO()):
        total_ms, _ = timed_call(lambda: train(client, folder))
    if not fit_ms:
        raise RuntimeError("The training function did not fit any pipelines.")
    return {"total_ms": total_ms, "training_only_ms": sum(fit_ms), "fits_ms": fit_ms}


def summary(samples):
    return {
        "n": len(samples),
        "mean": statistics.mean(samples),
        "stdev": statistics.stdev(samples) if len(samples) > 1 else None,
        "min": min(samples),
        "max": max(samples),
        "median": statistics.median(samples),
    }


def tracking(root, connect, repeats, train):
    pairs = []
    for index in range(repeats + 1):
        order = ["untracked", "tracked"] if index % 2 else ["tracked", "untracked"]
        pair = {"order": order, "pair": index}
        for condition in order:
            folder = inside(root, root / f"{condition}-{index}" / "example")
            folder.mkdir(parents=True)
            if condition == "tracked":
                with connect(f"tracked-{index}") as client:
                    pair[condition] = training_trial(train, client, folder)
            else:
                pair[condition] = training_trial(train, OfflineClient(), folder)
        for metric in ("total_ms", "training_only_ms"):
            pair.setdefault("difference", {})[metric] = (
                pair["tracked"][metric] - pair["untracked"][metric]
            )
        if index:
            pairs.append(pair)
    return {
        "pairs": pairs,
        "summary_ms": {
            condition: {
                metric: summary([pair[condition][metric] for pair in pairs])
                for metric in ("total_ms", "training_only_ms")
            }
            for condition in ("tracked", "untracked", "difference")
        },
    }


def disk_sizes(root, name):
    workspace = Workspace.open(inside(root, root / name / "workspace"))
    sizes = [
        inside(root, path).stat().st_size
        for path in inside(root, workspace.blobs).glob("*/*")
        if path.is_file()
    ]
    return {
        "blob_bytes": sum(sizes),
        "physical_blob_count": len(sizes),
        "sqlite_bytes": inside(root, workspace.database).stat().st_size,
    }


def deduplication(root, connect, source, counts):
    results = []
    for count in counts:
        name = f"dedup-{count}"
        with connect(name) as client:
            ids = {client.ingest_csv(source, "wine")["id"] for _ in range(count)}
        sizes = disk_sizes(root, name)
        if len(ids) != count or sizes["physical_blob_count"] != 1:
            raise RuntimeError("Unexpected version or blob count in the deduplication case.")
        results.append({"versions": count, "logical_bytes": source.stat().st_size * count, **sizes})
    return results


def synthetic_csv(path, index, size):
    # Fixed-width valid rows keep every case the same size and each file distinct.
    header = b"id,value\n"
    row = f"{index:08d},".encode() + b"0" * 1014 + b"\n"
    rows, remainder = divmod(max(0, size - len(header)), len(row))
    with path.open("wb") as handle:
        handle.write(header)
        if not rows:
            handle.write(f"{index},0\n".encode())
            return
        for _ in range(rows):
            handle.write(row)
        if remainder >= 4:
            handle.write(b"0," + b"0" * (remainder - 3) + b"\n")


def integrity(root, connect, cases, repeats):
    results = []
    for name, count, size in cases:
        source = inside(root, root / name / "synthetic.csv")
        with connect(name) as client:
            for index in range(count):
                synthetic_csv(source, index, size)
                client.ingest_csv(source, "synthetic")
            samples = []
            for _ in range(repeats):
                elapsed, report = timed_call(client.check_storage)
                if report["status"] != "healthy" or report["verified_blobs"] != count:
                    raise RuntimeError("Integrity benchmark expected a healthy workspace.")
                samples.append(elapsed)
        results.append(
            {
                "case": name,
                "files": count,
                **disk_sizes(root, name),
                "first_scan_ms": samples[0],
                "later_scans_ms": samples[1:],
                "later_summary_ms": summary(samples[1:]) if len(samples) > 1 else None,
            }
        )
    return results


def command_output(*args):
    try:
        return subprocess.check_output(
            args, stderr=subprocess.DEVNULL, text=True, timeout=20
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def environment():
    status = command_output("git", "status", "--porcelain")
    cpu = platform.processor() or None
    ram = None
    power = None
    if platform.system() == "Windows":
        raw = command_output(
            "powershell",
            "-NoProfile",
            "-Command",
            "$computer = Get-CimInstance Win32_ComputerSystem; "
            "$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1; "
            "$battery = Get-CimInstance Win32_Battery | Select-Object -First 1; "
            "@{cpu=$cpu.Name; ram=$computer.TotalPhysicalMemory; "
            "battery_status=$battery.BatteryStatus; charge=$battery.EstimatedChargeRemaining} "
            "| ConvertTo-Json -Compress",
        )
        hardware = json.loads(raw) if raw else {}
        cpu = hardware.get("cpu") or cpu
        ram = hardware.get("ram")
        # SYSTEM_POWER_STATUS begins with the ACLineStatus byte.
        power_status = ctypes.create_string_buffer(12)
        ac = None
        if ctypes.windll.kernel32.GetSystemPowerStatus(power_status):
            ac = {0: "offline", 1: "online"}.get(power_status.raw[0])
        power = {
            "ac_power": ac,
            "active_plan": command_output("powercfg", "/getactivescheme"),
            "battery_status": hardware.get("battery_status"),
            "estimated_charge_percent": hardware.get("charge"),
        }
    return {
        "os": platform.platform(),
        "cpu": cpu,
        "ram_bytes": ram,
        "power": power,
        "python": platform.python_version(),
        "packages": {pkg.metadata["Name"]: pkg.version for pkg in distributions()},
        "git_commit": command_output("git", "rev-parse", "HEAD"),
        "git_clean": status == "" if status is not None else None,
    }


def markdown(result):
    config = result["config"]
    lines = [
        "# Wine benchmark",
        "",
        "Baseline: same training code with tracking calls replaced by no-ops and the CSV supplied "
        "from memory.",
        "",
        f"Tracking uses {config['repeats']} measured pairs with one discarded warm-up per "
        "condition. "
        "Each run is one invocation of the two-classifier Wine example. Fit time sums the "
        "two pipeline fits, including preprocessing within fit. Differences are tracked minus "
        "untracked within each pair.",
        "",
        "| Condition | Time (ms per run) | N | Mean | Sample SD | Min | Max | Median |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for condition, metrics in result["tracking"]["summary_ms"].items():
        for metric, label in (("total_ms", "End to end"), ("training_only_ms", "Fit only")):
            row = metrics[metric]
            values = [
                f"{row[key]:.3f}" if row[key] is not None else "—"
                for key in ("mean", "stdev", "min", "max", "median")
            ]
            lines.append(f"| {condition} | {label} | {row['n']} | " + " | ".join(values) + " |")
    lines.extend(
        [
            "",
            "| Dataset versions | Logical bytes | Blob bytes | Physical blobs | SQLite bytes |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for row in result["deduplication"]:
        lines.append("| " + " | ".join(str(value) for value in row.values()) + " |")
    lines.extend(
        [
            "",
            "| Integrity case | Files | Blob bytes | First scan (ms) | Later scans N | "
            "Later scan times (ms) |",
            "|---|---:|---:|---:|---:|---|",
        ]
    )
    for row in result["integrity"]:
        later = ", ".join(f"{value:.3f}" for value in row["later_scans_ms"]) or "—"
        lines.append(
            f"| {row['case']} | {row['files']} | {row['blob_bytes']} | "
            f"{row['first_scan_ms']:.3f} | {len(row['later_scans_ms'])} | {later} |"
        )
    lines.extend(
        [
            "",
            "The first scan follows ingestion and may already benefit from the OS file cache. "
            "These results describe one machine and a small workload. They do not establish "
            "statistical significance.",
            "",
        ]
    )
    return "\n".join(lines)


def measure(options, train, register, server=local_api):
    result = {"environment": environment(), "config": vars(options).copy()}
    cases = [(f"check-{count}", count, 16_384) for count in options.integrity_counts]
    cases.append(("check-large", options.large_files, options.large_bytes))
    names = [
        *(f"tracked-{index}" for index in range(options.repeats + 1)),
        *(f"dedup-{count}" for count in options.dedup_counts),
        *(name for name, _, _ in cases),
    ]
    with tempfile.TemporaryDirectory(prefix="mlw-measure-") as directory:
        root = Path(directory).resolve()
        source_dir = inside(root, root / "dataset")
        source_dir.mkdir()
        register(OfflineClient(), source_dir)
        source = inside(root, source_dir / "wine.csv")
        with server(root, names) as connect:
            result["tracking"] = tracking(root, connect, options.repeats, train)
            result["deduplication"] = deduplication(root, connect, source, options.dedup_counts)
            result["integrity"] = integrity(root, connect, cases, options.integrity_repeats)
    output = Path(options.output_dir)
    for path in (output.resolve(), *output.resolve().parents):
        if (path / "workspace.json").exists() and (path / "metadata.sqlite3").exists():
            raise ValueError("Choose an output folder outside ML Workspace data.")
    if any((output / name).is_symlink() for name in ("results.json", "results.md")):
        raise ValueError("Result files must not be symlinks.")
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    report = markdown(result)
    (output / "results.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"Results written to {output.as_posix()}/results.json and results.md")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dedup-counts", type=int, nargs="+", default=[1, 5, 10])
    parser.add_argument("--integrity-counts", type=int, nargs="+", default=[1, 10, 50])
    parser.add_argument("--integrity-repeats", type=int, default=5)
    parser.add_argument("--large-files", type=int, default=10)
    parser.add_argument("--large-bytes", type=int, default=10 * MIB)
    parser.add_argument("--notes", default="")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    parser.add_argument("--output-dir", default=f"work/measurements/{stamp}")
    options = parser.parse_args()
    output = Path(options.output_dir)
    if (
        output.anchor
        or ".." in output.parts
        or any(part.casefold() == ".ml-workspace" for part in output.resolve().parts)
    ):
        parser.error("--output-dir must be a relative path outside personal workspaces.")
    counts = [
        options.repeats,
        options.integrity_repeats,
        options.large_files,
        *options.dedup_counts,
        *options.integrity_counts,
    ]
    if min(counts) < 1 or not 1 <= options.large_bytes <= 100 * MIB:
        parser.error("Counts must be positive and --large-bytes must be between 1 and 100 MiB.")
    if len(set(options.dedup_counts)) != len(options.dedup_counts) or len(
        set(options.integrity_counts)
    ) != len(options.integrity_counts):
        parser.error("Case counts must be distinct within each measurement.")
    example = runpy.run_path("examples/classification/train.py")
    train = example["train"]
    train.__globals__["SEED"] = options.seed
    measure(options, train, example["register_wine"])


if __name__ == "__main__":
    main()
