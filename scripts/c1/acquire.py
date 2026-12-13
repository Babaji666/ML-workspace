"""Freeze published identities, then fetch only those files and verify each digest."""

import concurrent.futures
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

BASE = Path(".cache/c1")
MANIFEST = Path("docs/c1/acquisition.json")
REV = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
REPO = "BAAI/bge-small-en-v1.5"
FILES = {
    "onnx/model.onnx",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
    "config.json",
    "1_Pooling/config.json",
    "sentence_bert_config.json",
    "special_tokens_map.json",
    "README.md",
}


def get(url):
    return urllib.request.urlopen(url, timeout=60)


def freeze():
    from packaging.tags import sys_tags
    from packaging.utils import parse_wheel_filename

    ranks = {tag: i for i, tag in enumerate(sys_tags())}
    upstream = json.loads((BASE / "upstream.json").read_text(encoding="utf-8"))
    assert upstream["sha"] == REV
    model = []
    for entry in upstream["siblings"]:
        name = entry["rfilename"]
        if name in FILES:
            model.append(
                dict(
                    name=name,
                    size=entry["size"],
                    algorithm="sha256" if "lfs" in entry else "git-blob-sha1",
                    digest=entry.get("lfs", {}).get("sha256", entry["blobId"]),
                    url=f"https://huggingface.co/{REPO}/resolve/{REV}/{name}",
                )
            )
    assert {item["name"] for item in model} == FILES
    pypi = json.loads((BASE / "pypi.json").read_text())
    with get("https://pypi.org/pypi/hf-xet/1.2.0/json") as response:
        pypi["hf-xet"] = json.load(response)
    wheels = []
    for name, metadata in pypi.items():
        candidates = []
        for file in metadata["urls"]:
            if file["filename"].endswith(".whl") and not file["yanked"]:
                parsed = parse_wheel_filename(file["filename"])
                if compatible := ranks.keys() & parsed[3]:
                    candidates.append((min(ranks[t] for t in compatible), file["filename"], file))
        file = min(candidates)[2]
        info = metadata["info"]
        licenses = [c for c in info["classifiers"] if c.startswith("License ::")]
        wheels.append(
            dict(
                project=name,
                version=info["version"],
                name=file["filename"],
                size=file["size"],
                algorithm="sha256",
                digest=file["digests"]["sha256"],
                license=info.get("license_expression") or licenses or info["license"],
                url=file["url"],
            )
        )
    with MANIFEST.open("x", encoding="utf-8") as target:
        json.dump(
            dict(
                repository=REPO,
                revision=REV,
                license="MIT",
                model=model,
                wheels=wheels,
                download_bytes=sum(a["size"] for a in model + wheels),
            ),
            target,
            indent=2,
        )


def fetch(folder, entry):
    path = BASE / folder / entry["name"]
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        part = path.with_suffix(path.suffix + ".part")
        with get(entry["url"] + ("?download=true" if folder == "model" else "")) as source:
            with part.open("wb") as dest:
                while data := source.read(1024 * 1024):
                    dest.write(data)
        check(part, entry)
        part.replace(path)
    check(path, entry)
    return str(path)


def check(path, entry):
    assert path.stat().st_size == entry["size"], path
    with path.open("rb") as body:
        if entry["algorithm"] == "git-blob-sha1":
            digest = hashlib.sha1(f"blob {entry['size']}\0".encode() + body.read()).hexdigest()
        else:
            digest = hashlib.file_digest(body, "sha256").hexdigest()
    assert digest == entry["digest"], path


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        freeze()
    else:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for future in [
                pool.submit(fetch, folder, item)
                for folder in ("wheels", "model")
                for item in manifest[folder]
            ]:
                print(future.result(), flush=True)
