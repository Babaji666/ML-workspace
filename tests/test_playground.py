"""Transport and numerical regressions for the local model playground."""

import hashlib
import json
import socket
import threading
import time
from contextlib import contextmanager

import httpx
import pytest
import uvicorn
from test_inference_model import trained  # noqa: F401

from ml_workspace.api import create_app
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace

PATH = "/api/v1/runs"


def endpoint(run):
    return f"{PATH}/{run['id']}/playground"


def body(metadata, values):
    return {
        "expected_model_digest": metadata["model_digest"],
        "expected_evaluator_revision": metadata["evaluator_revision"],
        "features": values,
    }


def test_available_and_unqualified(trained):
    client, runs, _, _ = trained
    tree = client.http.get(endpoint(runs["tree"]))
    assert tree.status_code == 200
    assert tree.headers["cache-control"] == "no-store"
    data = tree.json()
    assert data["state"] == "available" and data["classes"] == [0, 1, 2]
    assert data["capabilities"] == {"output_kind": "classification", "validation_samples": True}
    assert len(data["features"]) == 13
    assert client.http.get(endpoint(runs["logistic"])).json()["reason"] == "family_unqualified"
    assert client.http.get(f"{PATH}/missing/playground").status_code == 404


@pytest.mark.parametrize("child", [False, True])
def test_receipts_and_sklearn_parity(trained, child):
    client, runs, fitted, _ = trained
    run = runs["tree"]
    if child:
        run = client.get_run(client.rerun(run["id"])["run_id"])
    model, training = fitted[-1]
    path = endpoint(run)
    meta = client.http.get(path).json()
    names = [entry["name"] for entry in meta["features"]]
    rows = client.http.get(f"{PATH}/{run['id']}/predictions?limit=100").json()["items"]
    split = json.loads(client.artifact_bytes(run["id"], "split.json"))
    assert {item["row_index"] for item in rows} == set(split["validation"])
    for index in split["test"]:
        assert client.http.get(f"{PATH}/{run['id']}/predictions/{index}").status_code == 404

    for vector in [
        *[
            [
                float(v)
                for v in client.http.get(f"{PATH}/{run['id']}/predictions/{item['row_index']}")
                .json()["features"]
                .values()
            ]
            for item in rows
        ],
        *training[:8].tolist(),
    ]:
        values = dict(zip(names, vector, strict=True))
        response = client.http.post(path + "/predict", json=body(meta, values))
        assert response.status_code == 200, response.text
        payload = response.json()
        receipt = payload["receipt"]
        assert payload["persisted"] is False
        assert receipt["output_kind"] == "classification"
        assert receipt["predicted_class"] == model.predict([vector])[0]
        assert [item["class"] for item in receipt["probabilities"]] == model.classes_.tolist()
        assert [item["value"] for item in receipt["probabilities"]] == pytest.approx(
            model.predict_proba([vector])[0], abs=1e-12, rel=0
        )
        assert receipt["model_digest"] == meta["model_digest"]
        assert receipt["model_reference"] == meta["model_reference"]
        assert (
            receipt["input_sha256"]
            == hashlib.sha256(
                json.dumps([float(v).hex() for v in vector], separators=(",", ":")).encode()
            ).hexdigest()
        )
    assert client.get_run(run["id"]) == run


def test_signed_zero_and_request_boundaries(trained):
    client, runs, _, _ = trained
    path = endpoint(runs["tree"])
    meta = client.http.get(path).json()
    features = {feature["name"]: 0 for feature in reversed(meta["features"])}
    request = body(meta, features)
    raw = json.dumps(request, separators=(",", ":")).encode()
    name = meta["features"][0]["name"]
    negative = raw.replace(f'"{name}":0'.encode(), f'"{name}":-0'.encode())
    headers = {"content-type": "application/json; charset=utf-8"}
    post = path + "/predict"
    positive = client.http.post(post, content=raw, headers=headers).json()["receipt"]
    signed = client.http.post(post, content=negative, headers=headers).json()["receipt"]
    assert signed["inputs"][0]["binary64_hex"] == "-0x0.0p+0"
    assert signed["input_sha256"] != positive["input_sha256"]
    for size in (8191, 8192, 8193):
        padded = raw.ljust(size, b" ")
        response = client.http.post(
            post, content=iter([padded[:4000], padded[4000:]]), headers=headers
        )
        assert response.status_code == (413 if size > 8192 else 200)
    for data, status in (
        (raw.replace(b'"features":', b'"features":{},"features":'), 400),
        (raw.replace(b":0", b":true"), 422),
        (raw.replace(b":0", b':"2"'), 422),
        (raw.replace(b":0", b":1e400"), 422),
        (raw.replace(b":0", b":1e39"), 422),
        (raw.replace(b":0", b":null"), 422),
        (raw.replace(b":0", b":NaN"), 400),
        (raw.replace(b":0", b":" + b"1" * 65), 422),
        (raw.replace(b":0", b":" + b"[" * 15 + b"0" + b"]" * 15), 400),
        (raw + b"\xff", 400),
    ):
        response = client.http.post(post, content=data, headers=headers)
        assert response.status_code == status, response.text
        assert "receipt" not in response.json()
    for extra in ({"content-encoding": "gzip"}, {"content-type": "text/plain"}):
        assert client.http.post(post, content=raw, headers={**headers, **extra}).status_code == 415
    assert (
        client.http.post(post, json={**request, "expected_model_digest": "0" * 64}).status_code
        == 409
    )
    assert (
        client.http.post(post, json={**request, "expected_evaluator_revision": "old"}).status_code
        == 409
    )
    assert client.http.post(post, json=request, headers={"Origin": "null"}).status_code == 403
    assert client.http.get(path, headers={"Origin": "http://example.invalid"}).status_code == 403
    assert client.http.get(path, headers={"Host": "example.invalid"}).status_code == 403


def test_availability_evidence_states(trained, monkeypatch):
    client, runs, _, _ = trained
    tree = runs["tree"]
    original = WorkspaceService.run
    historical = {"remove_export": False, "status": "COMPLETED"}

    def run(service, run_id):
        record = original(service, run_id)
        if run_id == tree["id"]:
            record["status"] = historical["status"]
            if historical["remove_export"]:
                record["artifacts"] = [
                    entry
                    for entry in record["artifacts"]
                    if entry["name"] != "inference-model.v1.json"
                ]
        return record

    monkeypatch.setattr(WorkspaceService, "run", run)
    path = endpoint(tree)
    historical["status"] = "RUNNING"
    assert client.http.get(path).json()["reason"] == "run_incomplete"
    historical.update(status="COMPLETED", remove_export=True)
    response = client.http.get(path)
    assert response.status_code == 500 and response.json()["code"] == "invalid_evidence"


@contextmanager
def loopback(app):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        deadline = time.monotonic() + 10
        while not server.started and worker.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert server.started
        try:
            yield port
        finally:
            server.should_exit = True
            worker.join(10)
            assert not worker.is_alive()


def test_loopback_admission_tracks_actual_disconnected_workers(tmp_path, monkeypatch):
    workspace = Workspace.initialize(tmp_path / "workspace")
    app = create_app(workspace.root)
    started = {key: threading.Event() for key in ("one", "two")}
    release = threading.Event()
    calls = []
    original = WorkspaceService.run

    def blocked(service, run_id):
        calls.append(run_id)
        if run_id in started:
            started[run_id].set()
            assert release.wait(12)
            if run_id == "two":
                raise OSError("simulated disk failure")
        return original(service, run_id)

    monkeypatch.setattr(WorkspaceService, "run", blocked)
    with loopback(app) as port:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as http:
            first = socket.create_connection(("127.0.0.1", port), timeout=3)
            second = socket.create_connection(("127.0.0.1", port), timeout=3)
            try:
                first.sendall(
                    f"GET {PATH}/one/playground HTTP/1.1\r\nHost: localhost\r\n\r\n".encode()
                )
                second.sendall(
                    f"GET {PATH}/two/playground HTTP/1.1\r\nHost: localhost\r\n\r\n".encode()
                )
                assert started["one"].wait(3) and started["two"].wait(3)
                first.shutdown(socket.SHUT_RDWR)
                first.close()
                response = http.get(f"{PATH}/three/playground")
                assert response.status_code == 429 and response.headers["retry-after"] == "1"
                assert calls == ["one", "two"] or calls == ["two", "one"]
                release.set()
                assert b" 500 " in second.recv(4096)
                deadline = time.monotonic() + 3
                while http.get(f"{PATH}/three/playground").status_code == 429:
                    assert time.monotonic() < deadline
                assert http.get(f"{PATH}/three/playground").status_code == 404
            finally:
                release.set()
                first.close()
                second.close()


def test_asgi_rejects_oversize_chunk_before_reading_remainder(tmp_path):
    import asyncio

    app = create_app(Workspace.initialize(tmp_path / "workspace").root)
    sent = []
    chunks = iter([b" " * 4096, b" " * 4097])

    async def receive():
        return {"type": "http.request", "body": next(chunks), "more_body": True}

    async def send(message):
        sent.append(message)

    async def exercise():
        await app(
            {
                "type": "http",
                "http_version": "1.1",
                "scheme": "http",
                "method": "POST",
                "path": f"{PATH}/dummy/playground/predict",
                "root_path": "",
                "query_string": b"",
                "headers": [(b"content-type", b"application/json")],
                "client": ("127.0.0.1", 6000),
                "server": ("127.0.0.1", 8000),
            },
            receive,
            send,
        )

    asyncio.run(exercise())
    assert sent[0]["status"] == 413
