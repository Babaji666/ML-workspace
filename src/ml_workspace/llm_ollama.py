"""Initial text-generation adapter for a dedicated loopback Ollama instance."""

import hashlib
import json
import os
import shutil
import socket
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import httpx

from ml_workspace.llm_contracts import IDLE_SECONDS
from ml_workspace.llm_stream import read_generation
from ml_workspace.llm_windows import exited, owns_listener, process_tree

PORT = 11439
VERSION = "0.40.13"
PROFILE = "MLW_OLLAMA_QUALIFICATION"
METADATA_LIMIT = 256 * 1024
# Filled only after installed-runtime, model context and network-isolated qualification.
QUALIFIED_MODELS: dict[str, dict] = {}
# Qualified only in the previously observed, manually disconnected configuration.
OFFLINE_PROFILE = {
    "executable_sha256": "c1cca2937421d78877d5961746d25e33acd62e194d881f90fb63dca7f3e10f41",
    "models": {
        "a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67": {
            "template_token_upper_bound": 1024,
            "quantization": "Q4_K_M",
        },
    },
}


TRUSTED_PROFILE = {
    "executable_sha256": "78b3535503c3a79d6b8cd6eb1ae5819497b31b4ce73eac458a7c0bb1be1130ff",
    "models": {
        "a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67": {
            "name": "qwen2.5:0.5b",
            "runtime_version": "0.40.25",
            "template_token_upper_bound": 1024,
            "quantization": "Q4_K_M",
        }
    },
}


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read_json(path):
    with path.open("rb") as source:
        data = source.read(METADATA_LIMIT + 1)
    if len(data) > METADATA_LIMIT:
        raise ValueError("Runtime metadata exceeds the limit.")
    return json.loads(data)


class Ollama:
    adapter = "ollama.text.v1"
    qualification_only = False

    def __init__(self):
        found = shutil.which("ollama")
        self.executable = Path(found).resolve() if found else None
        self.models_root = Path(
            os.environ.get("OLLAMA_MODELS") or (Path.home() / ".ollama" / "models")
        ).resolve()
        self.profile = None
        self.offline_enabled = (
            self.qualification_only
            and os.name == "nt"
            and self.executable is not None
            and os.getenv("MLW_OFFLINE_LAB") == "1"
        )
        if self.qualification_only and os.environ.get(PROFILE):
            try:
                self.profile = read_json(Path(os.environ[PROFILE]))
            except (OSError, ValueError):
                self.profile = None
        self.available = (
            os.name == "nt"
            and self.executable is not None
            and isinstance(self.profile, dict)
            and self.profile.get("version") == VERSION
            and self.profile.get("qualified_offline") is True
            and isinstance(self.profile.get("models"), dict)
            and bool(QUALIFIED_MODELS)
            and self.profile["models"] == QUALIFIED_MODELS
        )

        self.trusted = False
        if (
            not self.qualification_only
            and os.name == "nt"
            and self.executable
            and os.getenv("MLW_TRUSTED_OLLAMA") == "1"
            and not os.getenv("MLW_OFFLINE_LAB")
            and not os.getenv(PROFILE)
        ):
            try:
                self.trusted = sha256(self.executable) == TRUSTED_PROFILE["executable_sha256"]
            except OSError:
                return
            if self.trusted:
                self.profile = TRUSTED_PROFILE
                self.available = True

    def discover(self):
        root = self.models_root / "manifests" / "registry.ollama.ai" / "library"
        if not root.is_dir():
            return []
        result = []
        for index, path in enumerate(root.glob("*/*")):
            if index >= 256:
                break
            if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
                continue
            try:
                manifest = read_json(path)
                layers = manifest["layers"]
                if (
                    not isinstance(layers, list)
                    or not any(
                        layer["mediaType"] == "application/vnd.ollama.image.model"
                        for layer in layers
                    )
                    or any("remote" in layer["mediaType"].lower() for layer in layers)
                ):
                    continue
                if not all(self.has_local_blob(layer) for layer in [manifest["config"], *layers]):
                    continue
                digest = self.manifest_identity(path, manifest)
                name = path.parent.name + ":" + path.name
                profile = OFFLINE_PROFILE if self.offline_enabled else self.profile
                eligible = None
                if self.offline_enabled or self.available:
                    eligible = profile["models"].get(digest)
                    if eligible and eligible.get("name", name) != name:
                        eligible = None
                result.append(
                    {
                        "name": name,
                        "digest": digest,
                        **({"quantization": eligible["quantization"]} if eligible else {}),
                        "qualified": bool(eligible),
                    }
                )
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return sorted(result, key=lambda model: model["name"])

    def manifest_identity(self, path, manifest):
        media = "application/vnd.docker.distribution.manifest.v2+json"
        layers = manifest["layers"]
        original = [layer for layer in layers if layer["mediaType"] == media]
        if not original:
            return sha256(path)
        if len(original) != 1 or layers[-1] != original[0]:
            raise ValueError("Ambiguous registry manifest identity.")
        digest = original[0]["digest"][7:]
        source_path = self.models_root / "blobs" / ("sha256-" + digest)
        if original[0]["size"] > METADATA_LIMIT or sha256(source_path) != digest:
            raise ValueError("Registry manifest digest failed verification.")
        source = read_json(source_path)
        if source != (manifest | {"layers": layers[:-1]}):
            raise ValueError("Registry manifest and local descriptors disagree.")
        return digest

    def has_local_blob(self, layer):
        digest, size = layer["digest"], layer["size"]
        if not valid_digest(digest) or type(size) is not int or size < 0:
            return False
        root = self.models_root / "blobs"
        blob = root / digest.replace(":", "-")
        return blob.resolve() == blob and blob.is_file() and blob.stat().st_size == size

    def exited(self, operation):
        return exited(operation)

    @contextmanager
    def open(self, operation, request, cancelled, *, log=None, offline=False, verify_launch=None):
        profile = OFFLINE_PROFILE if offline else self.profile
        enabled = self.offline_enabled if offline else self.available
        if not enabled or sha256(self.executable) != profile.get("executable_sha256"):
            raise RuntimeError("The local runtime failed identity verification.")
        qualified = profile.get("models", {}).get(request.digest)
        if not isinstance(qualified, dict) or qualified.get("name", request.model) != request.model:
            raise RuntimeError("Model context handling has no matching qualification.")
        if not any(
            m["name"] == request.model and m["digest"] == request.digest for m in self.discover()
        ):
            raise RuntimeError("Selected model identity is no longer installed.")
        if offline or self.trusted:
            self.verify_model_files(request)
        if verify_launch is not None:
            verify_launch()
        with self.start_server(operation, cancelled, log=log) as client:
            session = Session(client, request, qualified)
            session.identity()
            yield session

    def verify_model_files(self, request):
        name, separator, tag = request.model.partition(":")
        if not separator or any(
            part in {"", ".", ".."} or "/" in part or "\\" in part for part in (name, tag)
        ):
            raise ValueError("Invalid installed model identity.")
        root = self.models_root / "manifests" / "registry.ollama.ai" / "library"
        path = root / name / tag
        manifest = read_json(path)
        if self.manifest_identity(path, manifest) != request.digest:
            raise ValueError("Installed model manifest changed.")
        for layer in [manifest["config"], *manifest["layers"]]:
            if not self.has_local_blob(layer):
                raise ValueError("Installed model layer is unavailable.")
            blob = self.models_root / "blobs" / layer["digest"].replace(":", "-")
            if sha256(blob) != layer["digest"][7:]:
                raise ValueError("Installed model layer digest failed verification.")

    @contextmanager
    def start_server(self, operation, cancelled, *, log=None):
        if self.executable is None:
            raise RuntimeError("Ollama executable is unavailable.")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", PORT))
        with tempfile.TemporaryDirectory(prefix="mlw-ollama-") as scratch:
            home = Path(scratch)
            (home / ".ollama").mkdir()
            (home / ".ollama" / "server.json").write_text('{"disable_ollama_cloud":true}')
            environment = {
                key: value
                for key, value in os.environ.items()
                if key.upper()
                in {"SYSTEMROOT", "WINDIR", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS"}
            }
            environment.update(
                {
                    "USERPROFILE": scratch,
                    "HOME": scratch,
                    "TEMP": scratch,
                    "TMP": scratch,
                    "PATH": os.pathsep.join(
                        [
                            str(self.executable.parent),
                            str(Path(os.environ["SystemRoot"]) / "System32"),
                        ]
                    ),
                    "OLLAMA_MODELS": str(self.models_root),
                    "OLLAMA_NO_CLOUD": "1",
                    "OLLAMA_NOPRUNE": "1",
                    "OLLAMA_LLM_LIBRARY": "cpu",
                    "CUDA_VISIBLE_DEVICES": "-1",
                    "ROCR_VISIBLE_DEVICES": "-1",
                    "GGML_VK_VISIBLE_DEVICES": "-1",
                    "OLLAMA_HOST": f"127.0.0.1:{PORT}",
                    "OLLAMA_NUM_PARALLEL": "1",
                    "OLLAMA_MAX_LOADED_MODELS": "1",
                    "OLLAMA_MAX_QUEUE": "1",
                    "OLLAMA_KEEP_ALIVE": "0",
                    "NO_PROXY": "*",
                }
            )
            with process_tree(self.executable, environment, operation) as (process, handle):
                if cancelled.is_set():
                    raise RuntimeError("Dedicated runtime launch was cancelled.")
                ready = threading.Event()
                drain = threading.Thread(
                    target=drain_logs, args=(process.stdout, ready, log), daemon=True
                )
                drain.start()
                deadline = time.monotonic() + 15
                while not ready.wait(0.1):
                    if (
                        cancelled.is_set()
                        or process.poll() is not None
                        or time.monotonic() >= deadline
                    ):
                        raise RuntimeError("Dedicated runtime did not confirm local-only startup.")
                if not owns_listener(handle, PORT, self.executable):
                    raise RuntimeError("Dedicated runtime is not listening.")
                with httpx.Client(
                    base_url=f"http://127.0.0.1:{PORT}",
                    trust_env=False,
                    follow_redirects=False,
                    timeout=httpx.Timeout(IDLE_SECONDS, connect=2.0),
                ) as client:
                    yield client


def valid_digest(value):
    return (
        isinstance(value, str)
        and len(value) == 71
        and value.startswith("sha256:")
        and all(c in "0123456789abcdef" for c in value[7:])
    )


def drain_logs(source, ready, log=None):
    while line := source.readline(8192):
        if log is not None:
            log(line)
        if b"Ollama cloud disabled: true" in line:
            ready.set()


class Session:
    def __init__(self, client, request, qualified):
        self.client = client
        self.request = request
        self.qualified = qualified

    def metadata(self, method, route, **options):
        with self.client.stream(method, route, **options) as response:
            response.raise_for_status()
            result = bytearray()
            for chunk in response.iter_bytes(chunk_size=8192):
                if len(result) + len(chunk) > METADATA_LIMIT:
                    raise ValueError("Runtime metadata exceeds the limit.")
                result.extend(chunk)
        return json.loads(result)

    def identity(self):
        version = self.metadata("GET", "/api/version")["version"]
        models = self.metadata("GET", "/api/tags")["models"]
        model = next((model for model in models if model["name"] == self.request.model), None)
        if (
            version != self.qualified.get("runtime_version", VERSION)
            or model is None
            or model["digest"] != self.request.digest
            or (
                self.qualified.get("name")
                and model.get("details", {}).get("quantization_level")
                != self.qualified["quantization"]
            )
            or model.get("remote_host")
            or model.get("remote_model")
        ):
            raise RuntimeError("Runtime model identity changed.")
        shown = self.metadata("POST", "/api/show", json={"model": self.request.model})
        if (
            "completion" not in shown.get("capabilities", [])
            or shown.get("remote_host")
            or shown.get("remote_model")
        ):
            raise RuntimeError("Runtime model does not support local text completion.")
        return {
            "adapter": "ollama.text.v1",
            "version": version,
            "name": self.request.model,
            "digest": model["digest"],
            "quantization": model.get("details", {}).get("quantization_level"),
        }

    def generate(self, system, prompt, emit):
        # Each digest needs a conservative rendered-template/tokenizer envelope.
        overhead = self.qualified["template_token_upper_bound"]
        if type(overhead) is not int or not 1 <= overhead <= 4096:
            raise ValueError("Runtime context qualification is invalid.")
        bound = len(system.encode()) + len(prompt.encode()) + overhead
        if bound + self.request.output_tokens > self.request.context:
            raise ValueError("Prompt and reserved output exceed the qualified context.")
        effective = {
            "num_ctx": self.request.context,
            "num_gpu": 0,
            "num_predict": self.request.output_tokens,
            "temperature": self.request.temperature,
        }
        if self.request.seed is not None:
            effective["seed"] = self.request.seed
        body = {
            "model": self.request.model,
            "system": system,
            "prompt": prompt,
            "stream": True,
            "truncate": False,
            "shift": False,
            "keep_alive": 0,
            "options": effective,
        }
        with self.client.stream("POST", "/api/generate", json=body) as response:
            response.raise_for_status()
            metrics = read_generation(response.iter_bytes(), emit)
        if (
            metrics.get("input_tokens", 0) > bound
            or metrics.get("output_tokens", 0) > self.request.output_tokens
        ):
            raise ValueError("Runtime measurements exceed its qualified context or output bounds.")
        return metrics, {"sent_options": effective, "truncation": False, "context_shift": False}
