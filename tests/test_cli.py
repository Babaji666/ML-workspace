"""Exercise installed commands and SDK against a real local server."""

import json
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

from ml_workspace import Client
from ml_workspace.sdk import StorageIntegrityError


def test_training_uses_shared_split_and_stores_fitted_models(tmp_path):
    pytest.importorskip("sklearn")
    import io
    import pickle

    import numpy as np
    from sklearn.metrics import f1_score

    workspace = tmp_path / "workspace"
    command("init", "--workspace", str(workspace))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with server(workspace, port) as url, Client(url) as client:
        example = Path(__file__).resolve().parents[1] / "examples/classification/train.py"
        output = subprocess.check_output(
            [sys.executable, str(example), "--url", url], text=True, timeout=60
        )
        runs = [
            client.get_run(line.split()[-1]) for line in output.splitlines() if ", run " in line
        ]
        assert len(runs) == 2
        first, second = runs
        version_id = first["dataset_version_id"]
        assert second["dataset_version_id"] == version_id
        assert client.dataset_profile(version_id)["rows"] == 178
        split_bytes = client.artifact_bytes(first["id"], "split.json")
        assert split_bytes == client.artifact_bytes(second["id"], "split.json")
        split = json.loads(split_bytes)
        matrix = np.loadtxt(io.BytesIO(client.dataset_bytes(version_id)), delimiter=",", skiprows=1)
        assert sorted(split["train"] + split["validation"] + split["test"]) == list(range(178))
        validation = matrix[split["validation"]]
        for run in runs:
            assert run["status"] == "COMPLETED"
            assert "Fitting" in client.run_logs(run["id"])["items"][0]["message"]
            # Only load fixtures freshly produced by this test's own training process.
            model = pickle.loads(client.artifact_bytes(run["id"], "model.pkl"))
            predicted = model.predict(validation[:, :-1])
            assert run["metrics"]["validation_f1_macro"] == f1_score(
                validation[:, -1], predicted, average="macro"
            )
            manifest = json.loads(client.artifact_bytes(run["id"], "manifest.json"))
            assert manifest["dataset_digest"] == run["dataset_version"]["digest"]
            if manifest["preprocessing"] == "StandardScaler":
                np.testing.assert_allclose(
                    model.steps[0][1].mean_, matrix[split["train"], :-1].mean(axis=0)
                )
        assert client.check_storage()["orphan_blobs"] == []
        print(output)

    # The example has exited and its temporary source CSV is gone.
    with server(workspace, port) as url, Client(url) as client:
        comparison = command("--url", url, "compare", first["id"], second["id"])
        assert comparison["comparable"]
        assert comparison["differences"]["classifier"]["right"] == "DecisionTreeClassifier"
        for key, delta in comparison["delta_right_minus_left"].items():
            assert delta == second["metrics"][key] - first["metrics"][key]
        for original in runs:
            report = command("--url", url, "rerun", original["id"])
            assert report["matched"] and all(v == 0 for v in report["absolute_errors"].values())
            child = client.get_run(report["run_id"])
            assert "Repeating" in client.run_logs(child["id"])["items"][0]["message"]
            assert child["parent_run_id"] == original["id"]
            assert child["status"] == "COMPLETED"
            assert client.run_detail(child["id"])["reproduction"] == report
            assert client.compare_runs(original["id"], child["id"])["comparable"]
            assert json.loads(client.artifact_bytes(child["id"], "reproduction.json")) == report
            assert client.get_run(original["id"]) == original
        assert client.check_storage()["orphan_blobs"] == []

        # A completed record may contain an incorrectly reported score.
        copied_id = client.create_run(version_id, first["experiment_name"])["id"]
        client.log_values(
            copied_id,
            parameters=first["parameters"],
            metrics={**first["metrics"], "validation_accuracy": 0.0},
        )
        for name in ("train.py", "manifest.json", "split.json"):
            path = tmp_path / name
            path.write_bytes(client.artifact_bytes(first["id"], name))
            client.log_artifact(copied_id, path)
        client.finish_run(copied_id)
        mismatch = client.rerun(copied_id)
        assert not mismatch["matched"] and mismatch["absolute_errors"]["validation_accuracy"] > 0
        assert client.run_detail(mismatch["run_id"])["reproduction"] == mismatch


CLI = Path(sys.executable).with_name("mlw.exe" if sys.platform == "win32" else "mlw")


def command(*args):
    result = subprocess.run([str(CLI), *args], capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_serve_refuses_an_occupied_port_without_startup_banners(tmp_path):
    workspace = tmp_path / "workspace"
    command("init", "--workspace", str(workspace))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        result = subprocess.run(
            [str(CLI), "serve", "--workspace", str(workspace), "--port", str(port)],
            capture_output=True,
            text=True,
            timeout=15,
        )

    assert result.returncode != 0
    assert result.stdout == ""
    assert result.stderr == f"Port {port} is already in use. Start with --port <another number>.\n"


@contextmanager
def server(workspace, port):
    process = subprocess.Popen(
        [str(CLI), "serve", "--workspace", str(workspace), "--port", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        with httpx.Client(timeout=0.3, trust_env=False) as http:
            deadline = time.monotonic() + 10
            while True:
                assert process.poll() is None, "Local server exited before becoming ready"
                try:
                    if http.get(url + "/api/v1/health").status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                assert time.monotonic() < deadline, "Local server did not become ready"
                time.sleep(0.1)
        yield url
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_installed_cli_and_sdk_after_restart(tmp_path):
    workspace = tmp_path / "workspace"
    command("init", "--workspace", str(workspace))
    source = tmp_path / "data.csv"
    source.write_text("feature,target\n1,0\n2,1\n", encoding="utf-8")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with server(workspace, port) as url:
        version = command("--url", url, "ingest", str(source), "--name", "example")
        with Client(url) as sdk:
            run = sdk.create_run(version["id"])
            sdk.log_values(run["id"], parameters={"seed": 42}, metrics={"score": 0.75})
        failed = command("--url", url, "start-run", "--dataset-version", version["id"])["id"]
        command("--url", url, "log-message", failed, "Preparing features")
        command(
            "--url",
            url,
            "finish-run",
            failed,
            "--status",
            "FAILED",
            "--error-message",
            "Training stopped",
        )
        command("--url", url, "finish-run", run["id"])
    source.unlink()
    with server(workspace, port) as url:
        events = command("--url", url, "show-logs", failed)["items"]
        assert [e["message"] for e in events] == ["Preparing features", "Training stopped"]
        result = command("--url", url, "show-run", run["id"])
        assert result["status"] == "COMPLETED"
        assert result["parameters"] == {"seed": 42}
        assert result["dataset_version"]["id"] == version["id"]
        comparison = command("--url", url, "compare", run["id"], run["id"])
        assert not comparison["comparable"] and comparison["delta_right_minus_left"] == {}
        failure = subprocess.run(
            [str(CLI), "--url", url, "rerun", run["id"]], capture_output=True, text=True
        )
        assert failure.returncode == 1 and "Missing manifest.json" in failure.stderr

        assert command("--url", url, "check-storage")["status"] == "healthy"
        (workspace / "blobs/upload-pending").write_bytes(b"pending")
        assert command("--url", url, "check-storage")["status"] == "warnings"
        digest = result["dataset_version"]["digest"]
        (workspace / "blobs" / digest[:2] / digest).unlink()
        with Client(url) as sdk, pytest.raises(StorageIntegrityError) as caught:
            sdk.check_storage()
        fault = subprocess.run(
            [str(CLI), "--url", url, "check-storage"], capture_output=True, text=True
        )
        assert fault.returncode == 1
        assert json.loads(fault.stdout) == caught.value.report
        assert caught.value.report["missing_blobs"][0]["digest"] == digest
        (workspace / "metadata.sqlite3").unlink()
        incomplete = subprocess.run(
            [str(CLI), "--url", url, "check-storage"], capture_output=True, text=True
        )
        assert incomplete.returncode == 1 and "storage operation failed" in incomplete.stderr
