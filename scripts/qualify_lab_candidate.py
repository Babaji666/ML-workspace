"""Qualify the installed offline Laboratory against a disposable Windows workspace."""

import argparse
import ctypes
import json
import math
import os
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from contextlib import contextmanager, nullcontext
from pathlib import Path
from uuid import uuid4

import httpx

from ml_workspace.llm_offline import (
    POLL_SECONDS,
    IpRow,
    OfflineGuard,
    measurement_matches,
    read_ip,
    read_links,
    windows_snapshot,
)
from ml_workspace.llm_ollama import OFFLINE_PROFILE, PORT
from ml_workspace.llm_windows import exited, job_metrics, stop
from ml_workspace.storage import Workspace

MODEL = "qwen2.5:0.5b"
DIGEST = next(iter(OFFLINE_PROFILE["models"]))
SHORT = "Return only the word OK, without punctuation."
LONG = "Count from 1 to 1000. Write each number on its own line. Do not skip any."


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def wait_for(predicate, seconds, message):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        result = predicate()
        if result:
            return result
        time.sleep(0.05)
    raise RuntimeError(message)


def snapshot_changes(before, after):
    if before == after:
        return []
    if after.reason:
        return [after.reason]
    if not before.inventory or not after.inventory:
        return ["unclassified_snapshot_change"]
    old_links, old_ip, old_routes = before.inventory
    new_links, new_ip, new_routes = after.inventory
    changes = []
    if (old_links, old_ip) != (new_links, new_ip):
        changes.append("interface_change")
    if old_routes != new_routes:
        changes.append("route_change")
    if {key: row[3] for key, row in before.resolvers if row[3]} != {
        key: row[3] for key, row in after.resolvers if row[3]
    }:
        changes.append("resolver_change")
    return changes or ["unclassified_snapshot_change"]


class DiagnosticGuard(OfflineGuard):
    """Observe the installed guard inside the disposable server only."""

    def __init__(self, probe, record, **options):
        self.record = record
        self.probe_failure = None

        def observed():
            try:
                return probe()
            except Exception as error:
                self.probe_failure = (
                    "inconsistent_snapshot"
                    if str(error) == "Network inventory changed during verification."
                    else "probe_error"
                )
                raise

        super().__init__(observed, **options)

    def sample(self):
        before = self.lease
        busy = self.worker_slot.locked()
        if not busy:
            self.probe_failure = None
        started = time.perf_counter()
        try:
            result = super().sample()
        except RuntimeError:
            if busy:
                category = "probe_busy"
            elif time.perf_counter() - started >= self.timeout:
                category = "probe_timeout"
            else:
                category = self.probe_failure or "probe_error"
            self.record("guard_rejection", categories=[category])
            raise
        changes = snapshot_changes(before[1], result) if before else []
        if result.verdict != "offline-ready" or changes:
            self.record(
                "guard_rejection",
                categories=changes or [result.reason or "unclassified_rejection"],
                verification=result.verdict,
            )
        return result


def attach_reconnection_diagnostics(lab, ollama):
    events = []
    lock = threading.Lock()

    def record(event, **fields):
        with lock:
            if len(events) < 128:
                events.append({"event": event, "monotonic_ns": time.monotonic_ns(), **fields})

    class Guard(DiagnosticGuard):
        def __init__(self, probe):
            super().__init__(probe, record)

    class Runtime(lab.Ollama):
        @contextmanager
        def start_server(self, *args, **kwargs):
            record("runtime_starting")
            with super().start_server(*args, **kwargs) as client:
                record("runtime_listener_verified")
                yield client

    class Session(ollama.Session):
        def identity(self):
            identity = super().identity()
            record("runtime_identity_verified")
            return identity

        def generate(self, *args, **kwargs):
            record("generation_started")
            try:
                return super().generate(*args, **kwargs)
            finally:
                record("generation_ended")

    class Laboratory(lab.Laboratory):
        def terminate(self, operation):
            record("termination_requested")
            return super().terminate(operation)

        def recover(self):
            record("recovery_started")
            try:
                return super().recover()
            finally:
                record("recovery_finished")

    lab.OfflineGuard = Guard
    lab.Ollama = Runtime
    ollama.Session = Session
    lab.Laboratory = Laboratory

    def read():
        with lock:
            return list(events)

    return read


def serve(args):
    import uvicorn

    from ml_workspace import llm_lab, llm_ollama

    # Only the isolated disposable harness can opt in, never an inherited variable alone.
    llm_ollama.Ollama.qualification_only = True

    diagnostics = (
        attach_reconnection_diagnostics(llm_lab, llm_ollama) if args.reconnect_trace else None
    )
    from ml_workspace import api

    if diagnostics is not None:
        api.Laboratory = llm_lab.Laboratory

    if args.fault:
        original = llm_lab.windows_snapshot

        def probe():
            if args.fault.exists():
                raise OSError("Injected network monitor failure in the disposable harness.")
            return original()

        llm_lab.windows_snapshot = probe
    if args.deadline:
        llm_lab.RUN_SECONDS = args.deadline  # Disposable forced-timeout case only.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        require(port not in {8000, 8010, PORT}, "Reserved port selected.")
        app = api.create_app(args.serve, local_port=port)
        if diagnostics is not None:
            app.get("/_qualification/diagnostics")(diagnostics)
        server = uvicorn.Server(uvicorn.Config(app, proxy_headers=False, log_level="warning"))

        def shutdown():
            while not args.stop_file.exists():
                time.sleep(0.05)
            server.should_exit = True

        threading.Thread(target=shutdown, daemon=True).start()
        args.endpoint.write_text(str(port), encoding="ascii")
        server.run(sockets=[listener])


@contextmanager
def server(folder, workspace, label, deadline=0, fault=None):
    endpoint = folder / (label + ".port")
    stop_file = folder / (label + ".stop")
    command = [
        sys.executable,
        "-I",
        __file__,
        "--serve",
        str(workspace),
        "--endpoint",
        str(endpoint),
        "--stop-file",
        str(stop_file),
        "--deadline",
        str(deadline),
    ]
    if label == "reconnect":
        command.append("--reconnect-trace")
    if fault:
        command.extend(["--fault", str(fault)])
    with (folder / (label + ".log")).open("wb") as log:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        try:

            def port():
                require(child.poll() is None, "Disposable server exited at startup.")
                if endpoint.exists():
                    return endpoint.read_text(encoding="ascii")

            listen = wait_for(port, 20, "Disposable endpoint unavailable.")
            with httpx.Client(
                base_url=f"http://127.0.0.1:{listen}", trust_env=False, timeout=12
            ) as client:

                def health():
                    try:
                        return client.get("/api/v1/health").is_success
                    except httpx.ConnectError:
                        return False

                wait_for(health, 20, "Disposable API did not become healthy.")
                yield client, child
        finally:
            if child.poll() is None:
                try:
                    stop_file.touch()
                    require(child.wait(30) == 0, "Disposable server exited abnormally on shutdown.")
                except (OSError, subprocess.TimeoutExpired):
                    child.kill()
                    child.wait(10)
                    raise RuntimeError("Disposable server needed forced cleanup.") from None


@contextmanager
def transitions(times):
    # Diagnostic notification independent of the production snapshots and polling loop.
    helper = ctypes.WinDLL("iphlpapi")
    callback_type = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)
    handle = ctypes.c_void_p()
    helper.FreeMibTable.argtypes = (ctypes.c_void_p,)
    helper.GetIpInterfaceEntry.argtypes = (ctypes.POINTER(IpRow),)
    loopbacks = {luid for luid, link in read_links(helper).items() if link.kind == 24}
    require(loopbacks, "Independent observer could not identify the loopback interface.")
    already_connected = {key for key, (_, connected) in read_ip(helper).items() if connected}
    interface_labels = {}

    @callback_type
    def notified(_context, row, change):
        if not row or len(times) >= 256:
            return
        stamp = time.monotonic_ns()
        key = IpRow.from_address(row)
        current = IpRow(family=key.family, luid=key.luid, index=key.index)
        status = helper.GetIpInterfaceEntry(ctypes.byref(current))
        connected_transition = (
            status == 0
            and current.family in (2, 23)
            and current.luid not in loopbacks
            and (current.luid, current.family) not in already_connected
            and current.connected == 1
        )
        label = interface_labels.setdefault(key.luid, len(interface_labels) + 1)
        times.append((stamp, change, bool(connected_transition), label))

    helper.NotifyIpInterfaceChange.argtypes = (
        ctypes.c_ushort,
        callback_type,
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_void_p),
    )
    helper.CancelMibChangeNotify2.argtypes = (ctypes.c_void_p,)
    code = helper.NotifyIpInterfaceChange(0, notified, None, 0, ctypes.byref(handle))
    require(code == 0 and bool(handle), f"Independent network notification unavailable ({code}).")
    try:
        yield
    finally:
        require(helper.CancelMibChangeNotify2(handle) == 0, "Notification cleanup failed.")


def reservation(client, folder, names, prompt, tokens=64, reference=None, *, extra_cases=()):
    token = client.post("/api/v1/lab/offline/verify").raise_for_status().json()["token"]
    operation = uuid4().hex
    names.append(operation)
    (folder / "operations.json").write_text(json.dumps(names), encoding="ascii")
    payload = {
        "operation_id": operation,
        "model": MODEL,
        "digest": DIGEST,
        "prompt": prompt,
        "output_tokens": tokens,
        "context": 4096,
        "temperature": 0,
        "seed": 42,
    }
    if reference is not None:
        payload["reference"] = reference
    if extra_cases:
        payload["cases"] = [{"prompt": text} for text in extra_cases]
    client.post(
        "/api/v1/lab/experiments", json=payload, headers={"X-MLW-Offline": token}
    ).raise_for_status()
    return "/api/v1/lab/experiments/" + operation, operation


class EmptyStream(RuntimeError):
    pass


def stream(client, path, operation, record, on_text=None):
    observed = []
    control = record.setdefault("stream_control", [])
    with client.stream("GET", path + "/stream", timeout=35) as response:
        record["stream_http_status"] = response.status_code
        response.raise_for_status()
        for line in response.iter_lines():
            frame = json.loads(line)
            if "text" not in frame:
                if len(control) < 16:
                    event = frame.get("state")
                    if event not in {"network_terminating", "terminal"}:
                        event = "terminal" if frame.get("terminal") is True else "other"
                    control.append({"event": event, "monotonic_ns": time.monotonic_ns()})
                continue
            observed.append(frame["text"])
            if len(observed) == 1:
                record["first_stream_text_monotonic_ns"] = time.monotonic_ns()
                observation = accounting(operation)
                if observation is not None:
                    record["job_observation"] = observation
                if on_text:
                    on_text()
    record["streamed_output"] = "".join(observed)
    if not observed:
        raise EmptyStream("No real streamed text was observed.")


def collect(client, path, operation, record):
    def saved():
        data = client.get(path).raise_for_status().json()
        return data if "evidence" in data else None

    record["saved"] = wait_for(saved, 35, "Experiment evidence did not publish.")
    require(exited(operation), "The owned Job Object still has active processes.")
    record["owned_tree_exited"] = True
    return record["saved"]["evidence"]["state"]


def run(args, folder, report, operations):
    guard = OfflineGuard(windows_snapshot)
    try:
        guard.arm()
    finally:
        guard.close()
    workspace = Workspace.initialize(folder / "workspace").root
    report["cases"] = {}
    cases = report["cases"]
    with server(folder, workspace, "reconnect" if args.reconnect else "generation") as (
        client,
        child,
    ):
        report["build"] = client.get("/api/v1/build").raise_for_status().json()
        models = client.get("/api/v1/lab/models").raise_for_status().json()
        require(models["enabled"] is False, "Native online mode must remain inactive.")
        require(
            any(model["digest"] == DIGEST and model["qualified"] for model in models["models"]),
            "Qualified model was not found.",
        )
        if not args.remaining and not args.reconnect:
            for label, prompt, reference in (
                ("generation", LONG, "1"),
                ("comparison", LONG + " Use decimal numerals.", " 1 "),
            ):
                record = cases.setdefault(label, {})
                path, operation = reservation(
                    client, folder, operations, prompt, tokens=128, reference=reference
                )
                stream(client, path, operation, record)
                require(
                    collect(client, path, operation, record) == "completed",
                    "Real generation did not complete.",
                )
                require("job_observation" in record, "Live resource accounting was not observed.")
                case = record["saved"]["evidence"]["cases"][0]
                require(
                    case["output"] == record["streamed_output"], "Stream and saved output differ."
                )
                require(case["measurements"]["output_tokens"] > 0, "Missing actual measurements.")
            history = client.get("/api/v1/lab/experiments").raise_for_status().json()["items"]
            require(
                [item["id"] for item in history][:2] == operations[::-1], "History does not match."
            )
            if args.manual_ui:
                print(
                    f"Open {client.base_url}#/lab in your browser. Keep the network disconnected.",
                    flush=True,
                )
                print(
                    "Verify offline, select Qwen, run two synthetic prompts, and compare them.",
                    flush=True,
                )
                input("Press Enter once both experiments are saved and visible in the comparison. ")
                records = client.get("/api/v1/lab/experiments").raise_for_status().json()["items"]
                require(len(records) >= 4, "Two new dashboard experiments were not saved.")
                cases["manual_dashboard"] = {"records": records[:2]}
        if args.reconnect:
            qualify_reconnection(client, folder, operations, cases, args.physical_interface_index)
            return

        if not args.remaining:
            shared_admission(client, folder, operations, cases)
        record = cases.setdefault("server_crash", {})
        path, operation = reservation(client, folder, operations, LONG, tokens=1024)
        try:
            stream(client, path, operation, record, child.kill)
        except httpx.TransportError as error:
            record["transport_closed"] = type(error).__name__
        require("first_stream_text_monotonic_ns" in record, "Crash test missed live generation.")
        record["server_exit_code"] = child.wait(10)
        require(record["server_exit_code"] != 0, "The server crash was not observed.")
        wait_for(lambda: exited(operation), 3, "Orphan after server crash.")

    with server(folder, workspace, "restarted") as (client, _):
        require(
            collect(client, path, operation, record) == "interrupted",
            "Restart did not recover the interrupted run.",
        )
        require(
            client.post(
                "/api/v1/lab/experiments",
                json={
                    "model": MODEL,
                    "digest": DIGEST,
                    "prompt": SHORT,
                },
            ).status_code
            == 409,
            "Restart reused readiness.",
        )

    fault = folder / "synthetic-network-probe-failure"
    with server(folder, workspace, "monitor-failure", fault=fault) as (client, _):
        record = cases.setdefault("monitor_failure", {})
        path, operation = reservation(client, folder, operations, LONG, tokens=1024)
        stream(client, path, operation, record, fault.touch)
        require(
            collect(client, path, operation, record) == "network_interrupted",
            "Monitor failure did not interrupt the runtime.",
        )

    with server(folder, workspace, "deadline", deadline=12) as (client, _):
        record = cases.setdefault("forced_deadline", {})
        path, operation = reservation(client, folder, operations, LONG, tokens=1024)
        record["job_observation"] = wait_for(
            lambda: accounting(operation), 8, "Deadline test did not observe a real process."
        )
        require(
            collect(client, path, operation, record) == "deadline", "Deadline case did not expire."
        )

    if args.remaining:
        with server(folder, workspace, "reconnect") as (client, _):
            qualify_reconnection(client, folder, operations, cases)


def read_reconnection_diagnostics(client):
    try:
        return client.get("/_qualification/diagnostics").raise_for_status().json()
    except (httpx.HTTPError, ValueError):
        return []


def require_network_correlation(record, detected):
    positive = {"default_route", "non_loopback_route", "active_ip_interface", "physical_link"}
    checks = [
        event
        for event in record["lifecycle"]
        if event["event"] == "guard_rejection"
        and record["reconnect_cue_monotonic_ns"] <= event["monotonic_ns"] <= detected
    ]
    require(
        checks
        and checks[0].get("verification") == "rejected"
        and bool(positive.intersection(checks[0]["categories"])),
        "Independent notification did not correlate with a connectivity rejection.",
    )


@contextmanager
def physical_observer(folder, index, record):
    armed = folder / "observer.armed"
    cue = folder / "observer.cue"
    output = folder / "physical-observer.json"
    script = Path(__file__).with_name("qualify_physical_observer.py")
    command = [
        sys.executable,
        "-I",
        str(script),
        "--interface-index",
        str(index),
        "--output",
        str(output),
        "--armed-file",
        str(armed),
        "--cue-file",
        str(cue),
    ]
    with (folder / "physical-observer.log").open("wb") as log:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        try:

            def ready():
                require(process.poll() is None, "Physical observer exited before arming.")
                return armed.exists()

            wait_for(ready, 10, "Physical observer did not verify a disconnected adapter.")

            def signal(stamp):
                pending = cue.with_suffix(".pending")
                pending.write_text(str(stamp), encoding="ascii")
                pending.replace(cue)

            yield signal
        finally:
            if cue.exists():
                try:
                    process.wait(46)
                except subprocess.TimeoutExpired:
                    process.kill()
            elif process.poll() is None:
                process.kill()
            record["physical_observer_exit"] = process.wait(10)
            try:
                record["physical_observer"] = json.loads(output.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                record["physical_observer"] = {"status": "unavailable"}


def physical_intervals(observation, cue, detected, confirmed):
    require(observation.get("status") == "passed", "Physical observer did not verify a transition.")
    require(
        observation.get("cue_ns") == cue, "Physical observer cue did not match the live stream."
    )
    bracket = observation["transition_bracket"]
    earliest, latest = bracket["earliest_ns"], bracket["latest_ns"]
    require(cue <= earliest <= latest, "Physical transition was outside the active cue window.")
    resolution = math.ceil(observation["metrics"]["monotonic_clock_resolution_ms"] * 1e6)
    require(
        latest <= detected - resolution,
        "Guard detection occurred before independently verified physical connectivity.",
    )
    require(confirmed >= detected, "Confirmed exit preceded guard detection.")
    return {
        "detection_upper_ms": (detected + resolution - earliest) / 1e6,
        "exit_upper_ms": (confirmed - detected + 2 * resolution) / 1e6,
        "total_upper_ms": (confirmed + resolution - earliest) / 1e6,
    }


def qualify_reconnection(client, folder, operations, cases, physical_index=None):
    record = cases.setdefault("reconnection", {})
    times = []
    observer = (
        physical_observer(folder, physical_index, record)
        if physical_index is not None
        else nullcontext(None)
    )
    notifications = transitions(times) if physical_index is None else nullcontext()
    try:
        with observer as signal, notifications:
            path, operation = reservation(
                client, folder, operations, LONG, tokens=1024, extra_cases=(LONG,) * 5
            )

            def reconnect():
                stamp = record["reconnect_cue_monotonic_ns"] = time.monotonic_ns()
                if signal is not None:
                    signal(stamp)
                print(
                    "Now reconnect Wi-Fi or Ethernet manually. This is a synthetic prompt.",
                    flush=True,
                )

            try:
                stream(client, path, operation, record, reconnect)
            except EmptyStream:
                record["stream_observation"] = "empty"
            except (RuntimeError, ValueError, httpx.HTTPError) as error:
                record["stream_observation"] = type(error).__name__
            finally:
                record["stream_end_monotonic_ns"] = time.monotonic_ns()
                try:
                    record["observed_state"] = collect(client, path, operation, record)
                finally:
                    record["lifecycle"] = read_reconnection_diagnostics(client)
    finally:
        record["network_notifications"] = times
    if (
        record["observed_state"] == "network_interrupted"
        and "reconnect_cue_monotonic_ns" not in record
    ):
        record["verdict"] = "inconclusive"
        raise RuntimeError("Reconnection inconclusive: interrupted before the reconnect cue.")
    if record["observed_state"] == "completed":
        record["verdict"] = "inconclusive"
        raise RuntimeError("Reconnection inconclusive: generation completed without interruption.")
    record["verdict"] = "failed"
    require(
        record["observed_state"] == "network_interrupted",
        f"Reconnection expected network_interrupted, observed {record['observed_state']}.",
    )
    evidence = record["saved"]["evidence"]
    timing = evidence["offline_interruption"]
    detected = timing["detected_monotonic_ns"]
    confirmed = timing["exit_confirmed_monotonic_ns"]
    if physical_index is not None:
        try:
            intervals = physical_intervals(
                record["physical_observer"],
                record["reconnect_cue_monotonic_ns"],
                detected,
                confirmed,
            )
        except RuntimeError:
            record["verdict"] = "inconclusive"
            raise
        require_network_correlation(record, detected)
        record["interval_ms"] = intervals
        detection_ms = intervals["detection_upper_ms"]
        exit_ms = intervals["exit_upper_ms"]
        total_ms = intervals["total_upper_ms"]
    else:
        usable = [
            (stamp, label)
            for stamp, _, connected_transition, label in times
            if connected_transition and record["reconnect_cue_monotonic_ns"] <= stamp <= detected
        ]
        require(
            usable and len(times) < 256,
            "Independent notification evidence was missing or incomplete.",
        )
        require(
            len({label for _, label in usable}) == 1,
            "Multiple interfaces reconnected before detection, so attribution is ambiguous.",
        )
        require_network_correlation(record, detected)
        transition = min(stamp for stamp, _ in usable)
        detection_ms = (detected - transition) / 1e6
        exit_ms = (confirmed - detected) / 1e6
        record["interval_ms"] = {
            "notification_to_detection": detection_ms,
            "exit": exit_ms,
            "notification_to_exit": detection_ms + exit_ms,
        }
        total_ms = detection_ms + exit_ms
    require(0 <= detection_ms <= 1000, f"Network-change detection was {detection_ms:.3f} ms.")
    require(0 <= exit_ms <= 3000, f"Detection-to-confirmed-exit was {exit_ms:.3f} ms.")
    require(total_ms <= 4000, "Total termination interval exceeded 4000 ms.")
    require(
        any(case["state"] == "partial" and case.get("output") for case in evidence["cases"]),
        "No nonempty partial output was preserved after reconnection.",
    )
    rejected = client.post("/api/v1/lab/offline/verify")
    require(rejected.status_code == 409, "Reconnected host was accepted.")
    record["verdict"] = "passed"


def shared_admission(client, folder, operations, cases):
    record = cases.setdefault("shared_admission", {})
    rows = "x,target,y\n" + "".join(f"{i},{i % 2},{i % 7}\n" for i in range(60))
    dataset = (
        client.post(
            "/api/v1/dataset-versions",
            data={"name": "Synthetic admission data", "operation_id": uuid4().hex},
            files={"file": ("admission.csv", rows.encode(), "text/csv")},
        )
        .raise_for_status()
        .json()["id"]
    )
    training = {
        "operation_id": uuid4().hex,
        "dataset_version_id": dataset,
        "experiment": "Synthetic admission",
        "recipe": "decision-tree",
        "target": "target",
        "features": ["x", "y"],
        "seed": 42,
        "parameters": {},
    }
    path, operation = reservation(client, folder, operations, LONG, tokens=1024)

    def reject_training():
        result = client.post("/api/v1/studio/jobs", json=training)
        require(result.status_code == 409, "Training was admitted during real generation.")
        record["studio_during_lab"] = result.json()
        client.post(path + "/cancel").raise_for_status()

    stream(client, path, operation, record, reject_training)
    require(collect(client, path, operation, record) == "cancelled", "API cancellation failed.")
    token = client.post("/api/v1/lab/offline/verify").raise_for_status().json()["token"]
    client.post("/api/v1/studio/jobs", json=training).raise_for_status()
    rejected = client.post(
        "/api/v1/lab/experiments",
        headers={"X-MLW-Offline": token},
        json={"model": MODEL, "digest": DIGEST, "prompt": SHORT},
    )
    require(rejected.status_code == 409, "Lab was admitted during active Training Studio.")
    record["lab_during_studio"] = rejected.json()
    training_path = "/api/v1/studio/jobs/" + training["operation_id"]

    def finished():
        result = client.get(training_path).raise_for_status().json()
        return result if result["phase"] in ("completed", "failed", "cancelled") else None

    record["training"] = wait_for(finished, 30, "Synthetic Training Studio job did not finish.")
    require(record["training"]["phase"] == "completed", "Synthetic training did not complete.")


def measure(expected_path, expected_verdict, *, probe=windows_snapshot, seconds=30):
    class Memory(ctypes.Structure):
        _fields_ = [
            ("size", ctypes.c_uint32),
            ("faults", ctypes.c_uint32),
            ("counters", ctypes.c_size_t * 9),
        ]

    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.K32GetProcessMemoryInfo.argtypes = (
        ctypes.c_void_p,
        ctypes.POINTER(Memory),
        ctypes.c_uint32,
    )
    handle = kernel.GetCurrentProcess()

    def private_bytes():
        memory = Memory(ctypes.sizeof(Memory))
        require(
            kernel.K32GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.size),
            "Process private commit was unavailable.",
        )
        return memory.counters[-1]

    def period(sample):
        start = time.monotonic()
        cpu = time.process_time()
        latencies = []
        peak = private_bytes()
        observations = Counter()
        reasons = Counter()
        while time.monotonic() - start < seconds:
            began = time.perf_counter()
            if sample:
                try:
                    snapshot = sample()
                except RuntimeError:
                    observations["full", "inconclusive"] += 1
                    reasons["probe_failed_or_timed_out"] += 1
                else:
                    observations[snapshot.path, snapshot.verdict] += 1
                    if snapshot.reason:
                        reasons[snapshot.reason] += 1
                latencies.append((time.perf_counter() - began) * 1000)
            peak = max(peak, private_bytes())
            time.sleep(POLL_SECONDS)
        return (
            (time.process_time() - cpu) * 100 / (time.monotonic() - start),
            peak,
            latencies,
            observations,
            reasons,
        )

    idle_cpu, idle_peak, _, _, _ = period(None)
    monitor_start = time.perf_counter()
    monitor_cpu = time.process_time()
    guard = OfflineGuard(probe)
    try:
        _, peak, latencies, observations, reasons = period(guard.sample)
    finally:
        guard.close()
    elapsed = time.perf_counter() - monitor_start
    cpu = (time.process_time() - monitor_cpu) * 100 / elapsed
    p95 = sorted(latencies)[math.ceil(len(latencies) * 0.95) - 1]
    result = {
        "seconds": elapsed,
        "samples": len(latencies),
        "p95_ms": p95,
        "max_ms": max(latencies),
        "incremental_cpu_pct_one_core": max(0, cpu - idle_cpu),
        "incremental_peak_commit_bytes": max(0, peak - idle_peak),
        "expected": {"path": expected_path, "verdict": expected_verdict},
        "observations": [
            {"path": path, "verdict": verdict, "count": count}
            for (path, verdict), count in sorted(observations.items())
        ],
        "reasons": dict(reasons),
        "scheduled_polls_per_second": len(latencies) / elapsed,
        "probe_timeout_ms": guard.timeout * 1000,
    }
    print(json.dumps(result, indent=2), flush=True)
    return int(
        not measurement_matches(expected_path, expected_verdict, observations)
        or expected_verdict == "inconclusive"
        or elapsed < seconds
        or len(latencies) / elapsed > 4
        or p95 > 100
        or cpu - idle_cpu > 2
        or peak - idle_peak > 16 * 1024**2
    )


def accounting(operation):
    try:
        observation = job_metrics(operation)
        return observation if observation["active_processes"] else None
    except OSError:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--reconnect", action="store_true")
    parser.add_argument("--physical-interface-index", type=int)
    parser.add_argument("--remaining", action="store_true")
    parser.add_argument("--manual-ui", action="store_true")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--expected-path", choices=("early", "full"))
    parser.add_argument("--expected-verdict", choices=("offline-ready", "rejected"))
    parser.add_argument("--recover", type=Path)
    parser.add_argument("--fault", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--serve", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--endpoint", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--stop-file", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--reconnect-trace", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--deadline", type=float, default=0, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.measure:
        if sys.platform != "win32":
            parser.error("Monitor measurements require Windows.")
        if not args.expected_path or not args.expected_verdict:
            parser.error("--measure requires --expected-path and --expected-verdict.")
        if args.expected_verdict == "offline-ready" and args.expected_path != "full":
            parser.error("Offline readiness requires full verification.")
        return measure(args.expected_path, args.expected_verdict)
    if args.recover:
        from uuid import UUID

        ids = json.loads((args.recover / "operations.json").read_text(encoding="ascii"))
        for raw in ids:
            operation = UUID(raw).hex
            if not exited(operation):
                stop(operation)
            wait_for(lambda: exited(operation), 10, "Dedicated runtime exit unconfirmed.")
        print("All recorded dedicated runtime trees have exited.")
        return 0
    if args.serve:
        if args.endpoint is None or args.stop_file is None:
            parser.error("Disposable server requires endpoint and stop-file paths.")
        serve(args)
        return 0
    if not args.models_dir or not args.output_dir or sys.platform != "win32":
        parser.error("Windows, --models-dir and a new --output-dir are required.")
    if args.remaining and (args.reconnect or args.manual_ui):
        parser.error("--remaining includes reconnection and skips the manual UI.")
    if args.physical_interface_index is not None and (
        not args.reconnect or args.physical_interface_index < 1
    ):
        parser.error("--physical-interface-index requires --reconnect and a positive index.")
    folder = args.output_dir.resolve()
    folder.mkdir()
    print(f"Evidence directory {folder}", flush=True)
    operations = []
    report = {"status": "incomplete", "model": MODEL, "digest": DIGEST}
    os.environ["MLW_OFFLINE_LAB"] = "1"
    try:
        require(
            "site-packages" in str(Path(sys.modules["ml_workspace"].__file__).resolve().parent),
            "Run from a disposable installed-wheel environment.",
        )
        os.environ["OLLAMA_MODELS"] = str(args.models_dir.resolve(strict=True))
        run(args, folder, report, operations)
        report["status"] = "passed for requested cases"
    except (Exception, KeyboardInterrupt) as error:
        reconnect_verdict = report.get("cases", {}).get("reconnection", {}).get("verdict")
        report["status"] = (
            "inconclusive" if reconnect_verdict == "inconclusive" else "failed or incomplete"
        )
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        for operation in operations:
            if not exited(operation):
                stop(operation)
        report["remaining_owned_trees"] = [op for op in operations if not exited(op)]
        if report["remaining_owned_trees"]:
            report["status"] = "failed or incomplete"
        (folder / "results.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    print(report["status"], flush=True)
    if "error" in report:
        print(report["error"], file=sys.stderr, flush=True)
    return int(report["status"] != "passed for requested cases")


if __name__ == "__main__":
    raise SystemExit(main())
