"""Check termination of an owned synthetic encoder process with a bounded deadline."""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil

if len(sys.argv) == 3:
    import evaluate

    encoder = evaluate.Encoder(evaluate.MODEL)
    Path(sys.argv[2]).touch()
    while True:
        encoder.embed(["Synthetic evaluation input"] * 16)
else:
    with tempfile.TemporaryDirectory() as directory:
        ready = Path(directory) / "ready"
        # Worker is limited to its own synthetic-input loop and does not spawn subprocesses.
        command = [sys.executable, str(Path(__file__).resolve()), "worker", str(ready)]
        with subprocess.Popen(command, stdin=subprocess.DEVNULL) as child:
            owned = psutil.Process(child.pid)
            deadline = time.monotonic() + 10
            try:
                while not ready.exists() and child.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.02)
                assert ready.exists() and child.poll() is None
                descendants = owned.children(recursive=True)
                start = time.perf_counter()
            finally:
                descendants = owned.children(recursive=True) if owned.is_running() else []
                if child.poll() is None:
                    for process in reversed(descendants):
                        process.terminate()
                    child.terminate()
                child.wait(timeout=3)
            assert not owned.is_running()
            _, surviving = psutil.wait_procs(descendants, timeout=3)
            assert not surviving
            result = {
                "worker_exit_ms": (time.perf_counter() - start) * 1000,
                "exit_code": child.returncode,
                "descendants_at_check": len(descendants),
                "scope": "sampled owned tree termination, no Windows Job Object qualification",
            }
            Path(".cache/c1/cancel.json").write_text(json.dumps(result, indent=2))
            print(result)
