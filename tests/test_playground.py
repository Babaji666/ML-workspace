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

from ml_workspace.api import create_app
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace

pytest_plugins = ("test_inference_model",)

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
    import numpy as np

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

    classifier = model[-1]
    boundaries = []
    for node, feature in enumerate(classifier.tree_.feature):
        if feature < 0:
            continue
        reached = classifier.decision_path(training)[:, node].toarray().ravel() != 0
        threshold = classifier.tree_.threshold[node]
        narrowed = np.float32(threshold)
        for value in (
            threshold,
            np.nextafter(threshold, np.inf),
            np.nextafter(narrowed, np.float32(-np.inf)),
            np.nextafter(narrowed, np.float32(np.inf)),
        ):
            probe = training[reached][0].copy()
            probe[feature] = value
            boundaries.append(probe.tolist())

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
        *boundaries,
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
    underflow = negative.replace(b":-0", b":-1e-400")
    equivalent = client.http.post(post, content=underflow, headers=headers).json()["receipt"]
    assert equivalent["input_sha256"] == signed["input_sha256"]
    one = raw.replace(f'"{name}":0'.encode(), f'"{name}":1e0'.encode())
    adjacent = one.replace(b":1e0", b":1.0000000000000002")
    first, second = [
        client.http.post(post, content=data, headers=headers).json()["receipt"]
        for data in (one, adjacent)
    ]
    assert first["input_sha256"] != second["input_sha256"]
    assert first["probabilities"] == second["probabilities"]
    assert first["predicted_class"] == second["predicted_class"]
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

    def run(service, run_id, **options):
        record = original(service, run_id, **options)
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

    def blocked(service, run_id, **options):
        calls.append(run_id)
        if run_id in started:
            started[run_id].set()
            assert release.wait(12)
            if run_id == "two":
                raise OSError("simulated disk failure")
        return original(service, run_id, **options)

    monkeypatch.setattr(WorkspaceService, "run", blocked)
    with loopback(app) as port:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as http:
            first = socket.create_connection(("127.0.0.1", port), timeout=3)
            second = socket.create_connection(("127.0.0.1", port), timeout=3)
            try:
                payload = json.dumps(
                    {
                        "expected_model_digest": "0" * 64,
                        "expected_evaluator_revision": "test",
                        "features": {},
                    }
                ).encode()
                first.sendall(
                    (
                        f"POST {PATH}/one/playground/predict HTTP/1.1\r\nHost: localhost\r\n"
                        f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\n\r\n"
                    ).encode()
                    + payload
                )
                second.sendall(
                    f"GET {PATH}/two/playground HTTP/1.1\r\nHost: localhost\r\n\r\n".encode()
                )
                assert started["one"].wait(3) and started["two"].wait(3)
                first.shutdown(socket.SHUT_RDWR)
                first.close()
                response = http.get(f"{PATH}/three/playground")
                assert response.status_code == 429 and response.headers["retry-after"] == "1"
                explanation = http.get("/api/v1/models/three/model.pkl/decision-path/0")
                assert explanation.status_code == 429
                assert explanation.headers["retry-after"] == "1"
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
                "headers": [(b"host", b"127.0.0.1:8000"), (b"content-type", b"application/json")],
                "client": ("127.0.0.1", 6000),
                "server": ("127.0.0.1", 8000),
            },
            receive,
            send,
        )

    asyncio.run(exercise())
    assert sent[0]["status"] == 413


def test_loopback_partial_upload_disconnect_and_deadline(tmp_path):
    app = create_app(Workspace.initialize(tmp_path / "workspace").root)
    partial = (
        f"POST {PATH}/unused/playground/predict HTTP/1.1\r\nHost: localhost\r\n"
        "Content-Type: application/json\r\nContent-Length: 100\r\nExpect: 100-continue\r\n\r\n"
    ).encode()
    with (
        loopback(app) as port,
        httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as http,
    ):
        with (
            socket.create_connection(("127.0.0.1", port), timeout=8) as first,
            socket.create_connection(("127.0.0.1", port), timeout=8) as second,
        ):
            for connection in (first, second):
                connection.sendall(partial)
                assert b" 100 " in connection.recv(4096)
                connection.sendall(b"{")
            path = f"{PATH}/probe/playground"
            assert http.get(path).status_code == 429
            first.shutdown(socket.SHUT_RDWR)
            first.close()
            deadline = time.monotonic() + 3
            response = http.get(path)
            while response.status_code == 429:
                assert time.monotonic() < deadline
                response = http.get(path)
            assert response.status_code == 404
            assert b" 408 " in second.recv(4096)


def test_adapter_interface_supplies_other_feature_and_class_identities(trained, monkeypatch):
    from ml_workspace import playground_models
    from ml_workspace.playground_models import Capabilities, Feature, PreparedModel

    client, runs, _, _ = trained
    path = endpoint(runs["tree"])

    class FixtureAdapter:
        artifact_name = "inference-model.v1.json"
        evidence_names = ()

        def load(self, _service, _run):
            def predict(values):
                assert [value.hex() for value in values] == ["-0x0.0p+0", "0x1.0000000000000p+0"]
                return {
                    "output_kind": "classification",
                    "predicted_class": "ready",
                    "probabilities": [
                        {"class": "pending", "value": 0.1},
                        {"class": "ready", "value": 0.9},
                    ],
                }

            return PreparedModel(
                "synthetic",
                "fixture-reference",
                "1" * 64,
                "fixture-v1",
                (Feature("signal_strength", 0, 2), Feature("temperature", 0, 3)),
                ("pending", "ready"),
                Capabilities("classification", False),
                predict,
            )

    monkeypatch.setattr(playground_models, "ADAPTERS", (FixtureAdapter(),))
    meta = client.http.get(path).json()
    assert [item["name"] for item in meta["features"]] == ["signal_strength", "temperature"]
    assert meta["classes"] == ["pending", "ready"]
    assert meta["capabilities"]["validation_samples"] is False
    result = client.http.post(
        path + "/predict", json=body(meta, {"temperature": 1, "signal_strength": -0.0})
    )
    assert result.status_code == 200
    assert result.json()["receipt"]["predicted_class"] == "ready"


@pytest.mark.parametrize("environment", ["MLW_RC6_WORKSPACE", "MLW_PRE74_WORKSPACE"])
def test_archived_playground_is_read_only(tmp_path, environment):
    import os
    import shutil
    import sqlite3
    from contextlib import closing

    from fastapi.testclient import TestClient

    archived = os.environ.get(environment)
    if not archived:
        pytest.skip(f"Set {environment} to rehearse the archived workspace.")
    root = tmp_path / "archive"
    shutil.copytree(archived, root, ignore=shutil.ignore_patterns(".serve.lock"))

    def state():
        with closing(sqlite3.connect(root / "metadata.sqlite3")) as db:
            assert db.execute("PRAGMA user_version").fetchone() == (5,)
            sql = list(db.iterdump())
        blobs = {
            file.relative_to(root): hashlib.sha256(file.read_bytes()).digest()
            for file in (root / "blobs").rglob("*")
            if file.is_file()
        }
        return sql, blobs

    before = state()
    with TestClient(create_app(root), base_url="http://localhost") as http:
        runs = http.get(PATH).json()["items"]
        assert runs
        for run in runs:
            expected = (
                "family_unqualified"
                if run["parameters"]["model"] == "logistic"
                else "export_not_recorded"
            )
            response = http.get(endpoint(run))
            assert response.status_code == 200, response.text
            assert response.json()["reason"] == expected
            response = http.post(
                endpoint(run) + "/predict",
                json={
                    "expected_model_digest": "0" * 64,
                    "expected_evaluator_revision": "v1",
                    "features": {},
                },
            )
            assert response.status_code == 409
        assert http.get("/api/v1/storage/check").json()["status"] == "healthy"
    assert state() == before


def test_corrupt_export_returns_integrity_error(trained, tmp_path):
    client, runs, _, _ = trained
    tree = runs["tree"]
    export = next(item for item in tree["artifacts"] if item["name"] == "inference-model.v1.json")
    workspace = Workspace.open(tmp_path / "workspace")
    WorkspaceService(workspace).store.path(export["digest"]).write_bytes(b"broken")
    response = client.http.get(endpoint(tree))
    assert response.status_code == 500
    assert response.json()["code"] == "invalid_evidence"
    assert "receipt" not in response.json()


def test_playground_wire_preserves_tied_tree_output(trained, monkeypatch):
    import numpy as np
    from sklearn.tree import DecisionTreeClassifier

    from ml_workspace import playground_models
    from ml_workspace.inference_model import VerifiedModel, parse_export

    client, runs, _, _ = trained
    tree = runs["tree"]
    path = endpoint(tree)
    reference = DecisionTreeClassifier(max_depth=3, random_state=42)
    inputs = np.zeros((6, 13))
    reference.fit(inputs, [2, 1, 0, 2, 1, 0])
    artifact = next(
        entry for entry in tree["artifacts"] if entry["name"] == "inference-model.v1.json"
    )
    export = json.loads(client.artifact_bytes(tree["id"], artifact["name"]))
    export["nodes"] = [{"kind": "leaf", "probabilities": reference.tree_.value[0, 0].tolist()}]
    fixture = VerifiedModel(parse_export(json.dumps(export).encode()), artifact["digest"])
    monkeypatch.setattr(playground_models, "load_model", lambda _service, _run: fixture)
    meta = client.http.get(path).json()
    prediction = client.http.post(
        path + "/predict",
        json=body(meta, dict.fromkeys((f["name"] for f in meta["features"]), 0)),
    )
    assert prediction.status_code == 200
    receipt = prediction.json()["receipt"]
    assert receipt["predicted_class"] == reference.predict(inputs[:1])[0] == 0
    assert [item["class"] for item in receipt["probabilities"]] == reference.classes_.tolist()
    assert [item["value"] for item in receipt["probabilities"]] == pytest.approx(
        reference.predict_proba(inputs[:1])[0], abs=1e-12, rel=0
    )


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("parameters", "criterion", "entropy"),
        ("parameters", "min_samples_leaf", 2),
        ("packages", "scikit-learn", "1.9.0"),
        ("packages", "scipy", "1.18.0"),
        (None, "python", "3.12.9"),
        (None, "platform", "Linux-test"),
    ],
)
def test_intact_tree_outside_qualified_profile(trained, tmp_path, monkeypatch, section, key, value):
    from io import BytesIO

    client, runs, _, _ = trained
    run = runs["tree"]
    path = endpoint(run)
    metadata = client.http.get(path).json()
    service = WorkspaceService(Workspace.open(tmp_path / "workspace"))
    variants = {
        name: json.loads(client.artifact_bytes(run["id"], name))
        for name in ("manifest.json", "validation-predictions.v1.json", "inference-model.v1.json")
    }
    manifest, predictions, export = variants.values()
    (manifest if section is None else manifest[section])[key] = value

    def store(name, record):
        raw = json.dumps(record).encode("utf-8")
        digest, size = service.store.put(BytesIO(raw))
        return {"name": name, "digest": digest, "size_bytes": size}

    manifest_entry = store("manifest.json", manifest)
    predictions["artifact_digests"]["manifest.json"] = manifest_entry["digest"]
    predictions_entry = store("validation-predictions.v1.json", predictions)
    export["artifact_digests"]["manifest.json"] = manifest_entry["digest"]
    export["artifact_digests"][predictions_entry["name"]] = predictions_entry["digest"]
    export_entry = store("inference-model.v1.json", export)
    replacements = {
        entry["name"]: entry for entry in (manifest_entry, predictions_entry, export_entry)
    }
    original = WorkspaceService.run

    def view(instance, run_id, **options):
        record = original(instance, run_id, **options)
        if run_id == run["id"]:
            record["artifacts"] = [
                replacements.get(entry["name"], entry) for entry in record["artifacts"]
            ]
        return record

    monkeypatch.setattr(WorkspaceService, "run", view)
    response = client.http.get(path)
    assert response.status_code == 200
    assert response.json() == {
        "state": "unavailable",
        "run_id": run["id"],
        "reason": "recipe_unsupported",
    }
    result = client.http.post(path + "/predict", json=body(metadata, {}))
    assert result.status_code == 409
    assert result.json()["reason"] == "recipe_unsupported"

    # A contradictory export stays invalid even when the profile is outside qualification.
    export["run_id"] = "another-run"
    replacements[export_entry["name"]] = store(export_entry["name"], export)
    response = client.http.get(path)
    assert response.status_code == 500
    assert response.json()["code"] == "invalid_evidence"


@pytest.mark.parametrize(
    ("method", "suffix", "headers"),
    [
        ("GET", "", {"Origin": "null"}),
        ("POST", "/predict", {"Origin": "https://example.invalid"}),
        ("GET", "", {"Host": "example.invalid"}),
        ("POST", "/predict", {"Host": "example.invalid"}),
    ],
)
def test_forbidden_playground_responses_use_the_route_contract(tmp_path, method, suffix, headers):
    from fastapi.testclient import TestClient

    root = Workspace.initialize(tmp_path / "workspace").root
    with TestClient(create_app(root, local_port=8100), base_url="http://localhost:8100") as http:
        response = http.request(method, f"{PATH}/unused/playground" + suffix, headers=headers)
        assert response.status_code == 403
        assert response.headers["cache-control"] == "no-store"
        assert response.json() == {
            "code": "local_request_required",
            "detail": "Use the same local workspace origin.",
        }

        existing = http.post(f"{PATH}/unused/finish", headers={"Origin": "null"})
        assert existing.status_code == 403
        assert existing.json() == {
            "detail": "Cross-origin write refused.",
            "code": "cross_origin_write",
        }


def test_inference_skips_unrelated_artifacts(trained, tmp_path, monkeypatch):
    from ml_workspace import playground

    client, runs, _, _ = trained
    run = runs["tree"]
    path = endpoint(run)
    baseline = client.http.get(path).json()
    service = WorkspaceService(Workspace.open(tmp_path / "workspace"))
    model = next(a for a in run["artifacts"] if a["name"] == "model.pkl")
    with service.database.connect() as conn:
        conn.executemany(
            "INSERT INTO artifacts VALUES (?, ?, ?)",
            [(run["id"], f"extra-{index:05d}", model["digest"]) for index in range(10_000)],
        )
    prepare = playground.prepare_model

    def check_projection(service, record):
        assert len(record["artifacts"]) == 6
        return prepare(service, record)

    monkeypatch.setattr(playground, "prepare_model", check_projection)
    assert client.http.get(path).json() == baseline
    assert len(client.get_run(run["id"])["artifacts"]) == len(run["artifacts"]) + 10_000

    with service.database.connect() as conn:
        conn.execute("INSERT INTO parameters VALUES (?, 'unexpected', 'true')", (run["id"],))
    rejected = client.http.get(path)
    assert rejected.status_code == 500
    assert rejected.json()["code"] == "invalid_evidence"


def test_inference_parses_manifest_and_split_once(trained, monkeypatch):
    from ml_workspace import comparison

    client, runs, _, _ = trained
    parse = comparison.read_record
    counts = {"manifest.json": 0, "split.json": 0}

    def counted(run, read, name, schema):
        if name in counts:
            counts[name] += 1
        return parse(run, read, name, schema)

    monkeypatch.setattr(comparison, "read_record", counted)
    assert client.http.get(endpoint(runs["tree"])).status_code == 200
    assert counts == {"manifest.json": 1, "split.json": 1}


def test_inference_traverses_snapshot_once(trained, monkeypatch):
    import csv

    client, runs, _, _ = trained
    reader = csv.reader
    calls = []

    def counted(*args, **kwargs):
        calls.append(1)
        return reader(*args, **kwargs)

    monkeypatch.setattr(csv, "reader", counted)
    assert client.http.get(endpoint(runs["tree"])).status_code == 200
    assert len(calls) == 1
