"""Exercise installed commands and SDK against a real local server."""

import json
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

from ml_workspace import Client
from ml_workspace.cli import main
from ml_workspace.predictions import read_validation_predictions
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
            predictions = json.loads(
                client.artifact_bytes(run["id"], "validation-predictions.v1.json")
            )
            assert predictions["run_id"] == run["id"]
            assert [item["row_index"] for item in predictions["rows"]] == split["validation"]
            assert [item["predicted"] for item in predictions["rows"]] == predicted.tolist()
            assert [item["observed"] for item in predictions["rows"]] == validation[:, -1].tolist()
            evidence = read_validation_predictions(
                run, client.artifact_bytes, client.dataset_bytes(version_id)
            )
            assert evidence.row_count == 36
            assert [len(split[name]) for name in ("train", "validation", "test")] == [106, 36, 36]
            expected = [(1.0, 1.0), (33 / 36, 0.9229629629629629)][runs.index(run)]
            assert run["metrics"]["validation_accuracy"] == expected[0]
            assert run["metrics"]["validation_f1_macro"] == pytest.approx(expected[1], abs=1e-12)
            np.testing.assert_allclose(
                [item.probabilities for item in evidence.rows],
                model.predict_proba(validation[:, :-1]),
            )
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
            predictions = json.loads(
                client.artifact_bytes(child["id"], "validation-predictions.v1.json")
            )
            assert predictions["run_id"] == child["id"]
            assert [item["row_index"] for item in predictions["rows"]] == split["validation"]
            read_validation_predictions(
                child, client.artifact_bytes, client.dataset_bytes(version_id)
            )
            listed = client.list_runs(q=child["id"])["items"][0]
            assert listed["reproduction_summary"]["outcome"] == "reproduced"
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
        detail = client.run_detail(mismatch["run_id"])
        assert detail["reproduction"] == mismatch
        assert detail["reproduction_summary"]["outcome"] == "differs"
        report_file = next(a for a in detail["artifacts"] if a["name"] == "reproduction.json")
        digest = report_file["digest"]
        (workspace / "blobs" / digest[:2] / digest).write_bytes(b"damaged")
        checked = client.run_detail(detail["id"])["reproduction_summary"]
        assert checked["reason"] == "evidence_invalid"
        assert checked["verified_at"] == detail["reproduction_summary"]["verified_at"]
        assert client.list_runs(q=detail["id"])["items"][0]["reproduction_summary"] == checked


CLI = Path(sys.executable).with_name("mlw.exe" if sys.platform == "win32" else "mlw")


def command(*args):
    result = subprocess.run([str(CLI), *args], capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_serve_exclusively_owns_a_workspace_until_process_exit(tmp_path):
    workspace = tmp_path / "workspace"
    other = tmp_path / "other"
    command("init", "--workspace", str(workspace))
    command("init", "--workspace", str(other))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with server(workspace, port):
        refused = subprocess.run(
            [str(CLI), "serve", "--workspace", str(workspace / "."), "--port", "0"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert refused.returncode == 1
        assert refused.stdout == ""
        assert "This workspace already has a running server." in refused.stderr
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            other_port = listener.getsockname()[1]
        with server(other, other_port):
            pass

    # The server fixture forcibly terminates the process on Windows.
    with server(workspace, other_port) as url, Client(url) as client:
        assert client.overview()["runs"] == 0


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


@pytest.mark.parametrize("failure", [KeyboardInterrupt, RuntimeError])
def test_serve_closes_listener_on_exit(tmp_path, monkeypatch, capsys, failure):
    import uvicorn

    workspace = tmp_path / "workspace"
    command("init", "--workspace", str(workspace))
    listeners = []

    def fail_run(self, sockets):
        listeners.extend(sockets)
        raise failure("test shutdown")

    monkeypatch.setattr(uvicorn.Server, "run", fail_run)
    monkeypatch.setattr(sys, "argv", ["mlw", "serve", "--workspace", str(workspace), "--port", "0"])

    if failure is KeyboardInterrupt:
        try:
            with pytest.raises(SystemExit) as exit_info:
                raise SystemExit(main() or 0)
        except KeyboardInterrupt:
            pytest.fail("The CLI let KeyboardInterrupt escape")
        assert exit_info.value.code == 0
        assert capsys.readouterr().err == ""
    else:
        with pytest.raises(RuntimeError, match="test shutdown"):
            main()

    assert len(listeners) == 1
    assert listeners[0].fileno() == -1


@pytest.mark.skipif(sys.platform != "win32", reason="Ctrl+Break is a Windows console event")
def test_serve_shuts_down_quietly_on_ctrl_break(tmp_path):
    import ctypes

    attached = (ctypes.c_ulong * 1)()
    if not ctypes.windll.kernel32.GetConsoleProcessList(attached, len(attached)):
        pytest.skip("Ctrl+Break requires a shared Windows console")

    workspace = tmp_path / "workspace"
    command("init", "--workspace", str(workspace))
    output = tmp_path / "server.txt"
    with output.open("wb") as stream:
        with subprocess.Popen(
            [
                sys.executable,
                "-c",
                "from ml_workspace.cli import main; main()",
                "serve",
                "--workspace",
                str(workspace),
                "--port",
                "0",
            ],
            stdout=stream,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        ) as process:
            try:
                deadline = time.monotonic() + 10
                with httpx.Client(timeout=0.3, trust_env=False) as client:
                    while time.monotonic() < deadline:
                        log = output.read_text(encoding="utf-8")
                        assert process.poll() is None, log
                        for line in log.splitlines():
                            if line.startswith("Open the dashboard at "):
                                url = line.removeprefix("Open the dashboard at ")
                                break
                        else:
                            time.sleep(0.05)
                            continue
                        try:
                            if client.get(url + "api/v1/health").status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(0.05)
                    else:
                        pytest.fail("Local server did not become ready")
                process.send_signal(signal.CTRL_BREAK_EVENT)
                code = process.wait(timeout=10)
            finally:
                if process.poll() is None:
                    process.kill()
    transcript = output.read_text(encoding="utf-8")
    assert "Application shutdown complete" in transcript
    assert "Traceback" not in transcript
    assert code == 0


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
