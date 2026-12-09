"""Probe the installed Ollama without modifying the owner's configuration."""

import argparse
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from uuid import uuid4

from ml_workspace.llm_contracts import GenerateRequest
from ml_workspace.llm_ollama import Ollama, sha256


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
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This qualification procedure requires Windows.")
    if args.offline:
        offline_routes()
    runtime = Ollama()
    if runtime.executable is None:
        parser.error("Ollama is not installed.")
    if not args.offline:
        operation = uuid4().hex
        with runtime.start_server(operation, threading.Event()) as client:
            response = client.get("/api/version")
            response.raise_for_status()
            print(response.text)
        if not runtime.exited(operation):
            raise RuntimeError("Dedicated Ollama process tree still present.")
        print("Dedicated executable and loopback listener verified. Process tree exited.")
        return
    models = runtime.discover()
    selected = next((model for model in models if model["name"] == "deepseek-coder:6.7b"), None)
    if selected is None:
        parser.error("The complete existing DeepSeek Coder model is required.")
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
    with runtime.open(operation, request, threading.Event()) as session:
        results["identity"] = session.identity()
        if args.offline:
            for prompt in (
                request.prompt,
                "Write a Python list containing the strings 'café' and '東京'.",
            ):
                pieces = []
                metrics, options = session.generate(request.system, prompt, pieces.append)
                if not pieces or session.identity() != results["identity"]:
                    raise RuntimeError("Synthetic generation did not reconcile.")
                results["generations"].append(
                    {"output": "".join(pieces), "observations": metrics, "settings": options}
                )
            offline_routes()
    results["process_tree_exited"] = runtime.exited(operation)
    if not results["process_tree_exited"]:
        raise RuntimeError("Dedicated Ollama process tree still present.")
    print(json.dumps(results, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
