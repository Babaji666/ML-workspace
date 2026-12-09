"""Run the offline-only Qwen qualification cases from the PowerShell entry point."""

import argparse
import json
import os
import subprocess
import threading
import time
import traceback
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx

from ml_workspace.llm_contracts import GenerateRequest, evaluate_answer
from ml_workspace.llm_ollama import VERSION, Ollama, read_json, sha256
from ml_workspace.llm_windows import job_metrics, stop

MODEL = "qwen2.5:0.5b"
DIGEST = "a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67"
OVERHEAD = 1024
LOG_LIMIT = 512 * 1024
SYSTEM = "Follow the prompt and return plain text."
ISOLATION_PROBE = r"""
$ErrorActionPreference = 'Stop'
$loopback = @(Get-NetIPAddress | Where-Object { $_.IPAddress -in '127.0.0.1','::1' } |
  Select-Object -ExpandProperty InterfaceIndex -Unique)
if (-not $loopback.Count) { throw 'Could not identify loopback interfaces.' }
$links = @(Get-NetIPInterface -ConnectionState Connected |
  Where-Object { $_.InterfaceIndex -notin $loopback } |
  Select-Object InterfaceAlias,AddressFamily)
$routes = @(Get-NetRoute | Where-Object {
  $_.DestinationPrefix -in '0.0.0.0/0','::/0' -and $_.InterfaceIndex -notin $loopback
} | Select-Object InterfaceAlias,DestinationPrefix)
[pscustomobject]@{
  links=$links; default_routes=$routes
  physical_up=@(Get-NetAdapter -Physical | Where-Object Status -eq 'Up' |
    Select-Object -ExpandProperty Name)
} | ConvertTo-Json -Compress -Depth 4
"""


def isolation():
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run(
        [str(shell), "-NoProfile", "-NonInteractive", "-Command", ISOLATION_PROBE],
        capture_output=True,
        timeout=12,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    state = json.loads(result.stdout)
    if any(state[key] for key in ("links", "default_routes", "physical_up")):
        raise RuntimeError("Offline check blocked the run. Active networking: " + json.dumps(state))
    return state


class Results:
    def __init__(self, folder):
        self.folder = folder
        self.report = {"status": "incomplete", "model": MODEL, "runs": []}
        self.logged = 0
        self.log_lock = threading.Lock()

    def log(self, line):
        with self.log_lock:
            remaining = LOG_LIMIT - self.logged
            if remaining <= 0:
                return
            with (self.folder / "ollama.log").open("ab") as target:
                self.logged += target.write(line[:remaining])

    def save(self):
        temp = self.folder / "results.tmp"
        temp.write_text(json.dumps(self.report, indent=2, ensure_ascii=True), encoding="utf-8")
        temp.replace(self.folder / "results.json")


def verified_runtime(root, results):
    runtime = Ollama()
    runtime.models_root = root.resolve(strict=True)
    if runtime.executable is None:
        raise RuntimeError("Installed Ollama executable was not found.")
    manifest = runtime.models_root / "manifests/registry.ollama.ai/library/qwen2.5/0.5b"
    data = read_json(manifest)
    listing = runtime.discover()
    if not any((m["name"], m["digest"]) == (MODEL, DIGEST) for m in listing):
        raise RuntimeError("The installed Qwen model does not match the qualification digest.")
    verified = []
    for layer in [data["config"], *data["layers"]]:
        digest = layer["digest"][7:]
        if sha256(runtime.models_root / "blobs" / ("sha256-" + digest)) != digest:
            raise RuntimeError("Model blob failed SHA-256 verification.")
        verified.append({"sha256": digest, "size_bytes": layer["size"]})
    executable_hash = sha256(runtime.executable)
    results.report["provenance"] = {
        "digest": DIGEST,
        "local_manifest_sha256": sha256(manifest),
        "executable_sha256": executable_hash,
        "verified_blobs": verified,
    }
    # In-memory override for these synthetic cases only. The runtime allowlist stays empty.
    runtime.profile = {
        "version": VERSION,
        "executable_sha256": executable_hash,
        "models": {DIGEST: {"template_token_upper_bound": OVERHEAD}},
    }
    runtime.available = True
    return runtime


@contextmanager
def owned_session(runtime, results, label, request):
    operation = uuid4().hex
    cancelled = threading.Event()
    finished = threading.Event()
    faults = []
    record = {"name": label, "operation": operation}
    results.report["runs"].append(record)
    record["isolation_before"] = isolation()

    def monitor():
        deadline = time.monotonic() + 180
        while not finished.wait(1):
            try:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Owned qualification session exceeded 180 seconds.")
                isolation()
            except Exception as error:
                faults.append(str(error))
                cancelled.set()
                stop(operation)
                return

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    try:
        with runtime.open(operation, request, cancelled, log=results.log) as session:
            record["identity"] = session.identity()
            try:
                yield session, record, operation, cancelled
            finally:
                record["windows_job"] = job_metrics(operation)
                record["gpu_memory"] = "unmeasured; CPU-only settings requested"
    finally:
        finished.set()
        thread.join(15)
        if thread.is_alive():
            raise RuntimeError("Isolation monitor did not terminate.")
        record["tree_exited"] = runtime.exited(operation)
        if faults:
            record["monitor_failure"] = faults[0]
        results.save()
        if not record["tree_exited"] or faults:
            raise RuntimeError(faults[0] if faults else "Dedicated process tree still active.")


def with_prompt(session, cancelled, prompt, emit):
    isolation()
    if cancelled.is_set():
        raise RuntimeError("Qualification stopped before sending a prompt.")
    return session.generate(SYSTEM, prompt, emit)


def generate(session, cancelled, record, prompt, reference=None):
    isolation()
    if cancelled.is_set():
        raise RuntimeError("Qualification stopped before sending a prompt.")
    output = []
    start = time.perf_counter()
    first = None

    def emit(fragment):
        nonlocal first
        if cancelled.is_set():
            raise RuntimeError("Qualification monitor requested stop.")
        if first is None:
            first = time.perf_counter() - start
        output.append(fragment)

    metrics, options = session.generate(SYSTEM, prompt, emit)
    elapsed = time.perf_counter() - start
    if not output or not 0 < metrics.get("output_tokens", 0) <= session.request.output_tokens:
        raise RuntimeError("Runtime returned no measured output.")
    if session.identity() != record["identity"]:
        raise RuntimeError("Model identity changed after generation.")
    item = {
        "prompt": prompt,
        "output": "".join(output),
        "text_frames": len(output),
        "first_text_ms": first * 1000,
        "elapsed_ms": elapsed * 1000,
        "metrics": metrics,
        "settings_sent": options,
    }
    if reference is not None:
        item["reference"] = reference
        item["evaluation"] = evaluate_answer(item["output"], reference)
    record.setdefault("cases", []).append(item)


def run_cases(runtime, results):
    request = GenerateRequest(model=MODEL, digest=DIGEST, prompt="Synthetic", output_tokens=64)
    with owned_session(runtime, results, "generation-and-context", request) as run:
        session, record, _, cancelled = run
        generate(session, cancelled, record, "Respond with exactly the text: a + b", "a + b")
        generate(session, cancelled, record, "Repeat this: café 東京", "café 東京")
        budget = request.context - request.output_tokens - OVERHEAD - len(SYSTEM.encode())
        prefix = "Read this synthetic padding, then answer OK. "
        boundary = (prefix + "alpha beta gamma " * budget)[:budget]
        generate(session, cancelled, record, boundary)
        fragments = []
        try:
            with_prompt(session, cancelled, boundary + "x", fragments.append)
        except ValueError as error:
            if "reserved output" not in str(error) or fragments:
                raise
            record["one_byte_over_conservative_boundary_rejected"] = True
        else:
            raise RuntimeError("Context overflow was accepted.")
    request = request.model_copy(update={"output_tokens": 1024})
    with owned_session(runtime, results, "cancel-during-stream", request) as run:
        session, record, operation, cancelled = run
        output = []

        def cancel_on_text(text):
            output.append(text)
            if len(output) == 1:
                stop(operation)

        try:
            with_prompt(
                session,
                cancelled,
                "Continue counting from one. Write one number per line for at least 500 lines.",
                cancel_on_text,
            )
        except httpx.TransportError as error:
            record["stream_interrupted"] = type(error).__name__
        except ValueError as error:
            if "no complete terminal frame" not in str(error):
                raise
            record["stream_interrupted"] = type(error).__name__
        else:
            raise RuntimeError("Generation completed before cancellation was observed.")
        finally:
            record["partial_output"] = "".join(output)
        if not output:
            raise RuntimeError("Cancellation was not tested after actual streaming text.")
    request = request.model_copy(update={"output_tokens": 32})
    with owned_session(runtime, results, "recovery-after-cancellation", request) as run:
        session, record, _, cancelled = run
        generate(session, cancelled, record, "Reply with OK.", "OK")
    results.report["isolation_after"] = isolation()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    results = Results(args.output_dir)
    try:
        results.report["isolation_preflight"] = isolation()
        runtime = verified_runtime(args.models_dir, results)
        run_cases(runtime, results)
        results.report["status"] = "offline cases passed"
    except Exception as error:
        results.report["status"] = "failed or blocked"
        results.report["failure"] = str(error)
        traceback.print_exc()
        return 1
    finally:
        results.save()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
