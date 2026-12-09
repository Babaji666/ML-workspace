"""Probe the installed Ollama without modifying the owner's configuration."""

import argparse
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from uuid import uuid4

from ml_workspace.llm_contracts import GenerateRequest, evaluate_answer
from ml_workspace.llm_ollama import Ollama, sha256

MODEL = "qwen2.5:0.5b"
MODEL_DIGEST = "a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67"


def offline_routes():
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run(
        [
            str(shell),
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "$ErrorActionPreference='Stop'; "
            "if (@(Get-NetRoute | Where-Object DestinationPrefix -in '0.0.0.0/0','::/0').Count "
            "-or @(Get-NetAdapter -Physical | Where-Object Status -eq 'Up').Count) { exit 9 }",
        ],
        capture_output=True,
        timeout=15,
        check=False,
    )
    if result.returncode:
        raise SystemExit("Isolation check failed. Disconnect external network links first.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Generate synthetic text offline.")
    parser.add_argument("--models-dir", type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This qualification procedure requires Windows.")
    if args.offline:
        offline_routes()
    runtime = Ollama()
    runtime.models_root = args.models_dir.resolve(strict=True)
    if runtime.executable is None:
        parser.error("Ollama is not installed.")
    models = runtime.discover()
    selected = next((m for m in models if (m["name"], m["digest"]) == (MODEL, MODEL_DIGEST)), None)
    if selected is None:
        parser.error("The complete existing Qwen2.5 model with the expected digest is required.")
    manifest = runtime.models_root / "manifests/registry.ollama.ai/library/qwen2.5/0.5b"
    data = json.loads(manifest.read_bytes())
    for layer in [data["config"], *data["layers"]]:
        digest = layer["digest"][7:]
        if sha256(runtime.models_root / "blobs" / ("sha256-" + digest)) != digest:
            raise RuntimeError("Model blob failed SHA-256 verification.")
    # This in-memory profile authorizes only the synthetic probe. It is never installed.
    runtime.profile = {
        "version": "0.40.13",
        "executable_sha256": sha256(runtime.executable),
        "models": {selected["digest"]: {"template_token_upper_bound": 1024}},
    }
    runtime.available = True
    operation = uuid4().hex
    request = GenerateRequest(
        model=selected["name"],
        digest=selected["digest"],
        system="You write short programming examples.",
        prompt="Write a Python expression that adds two integers.",
        output_tokens=32,
    )
    results = {"identity": None, "generations": [], "process_tree_exited": False}
    results["local_manifest_sha256"] = sha256(manifest)
    with runtime.open(operation, request, threading.Event()) as session:
        results["identity"] = session.identity()
        if args.offline:
            for prompt, reference in (
                (request.prompt, "a + b"),
                (
                    "Write a Python list containing the strings 'café' and '東京'.",
                    "['café', '東京']",
                ),
            ):
                pieces = []
                metrics, options = session.generate(request.system, prompt, pieces.append)
                if not pieces or session.identity() != results["identity"]:
                    raise RuntimeError("Synthetic generation did not reconcile.")
                results["generations"].append(
                    {
                        "output": "".join(pieces),
                        "observations": metrics,
                        "settings": options,
                        "reference": reference,
                        "evaluation": evaluate_answer("".join(pieces), reference),
                    }
                )
            fragments = []
            try:
                session.generate(request.system, "a" * 4096, fragments.append)
            except ValueError as error:
                if "reserved output" not in str(error) or fragments:
                    raise
            else:
                raise RuntimeError("Oversized request was accepted.")
            results["oversized_request_rejected"] = True
            offline_routes()
    results["process_tree_exited"] = runtime.exited(operation)
    if not results["process_tree_exited"]:
        raise RuntimeError("Dedicated Ollama process tree still present.")
    print(json.dumps(results, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
