"""Approved laptop follow-up only. No installs, model imports or user inputs."""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from run import digest, main, root, trial


def batch(folder, sid, name):
    base = Path(sys.base_prefix)
    for item in ["python.exe", "python312.dll", "vcruntime140.dll", "vcruntime140_1.dll"]:
        shutil.copyfile(base / item, folder / item)
    shutil.copyfile(Path(__file__).with_name("sample.py"), folder / "sample.py")
    with zipfile.ZipFile(folder / "python312.zip", "w") as z:
        lib = base / "Lib"
        for file in [
            *sorted((lib / "encodings").glob("*.py")),
            *[
                lib / (m + ".py")
                for m in (
                    "threading",
                    "functools",
                    "types",
                    "_weakrefset",
                    "reprlib",
                    "operator",
                    "keyword",
                    "collections/__init__",
                    "heapq",
                    "warnings",
                    "contextlib",
                    "abc",
                    "weakref",
                    "copyreg",
                    "linecache",
                    "tokenize",
                    "token",
                )
            ],
        ]:
            z.write(file, file.relative_to(lib))
    (folder / "python312._pth").write_text("python312.zip\n", encoding="ascii")
    for file in folder.iterdir():
        if file.name not in {"private", "private.exe", "secret", "probe.exe", "input"}:
            subprocess.run(
                [root / "System32/icacls.exe", file, "/grant", "*" + sid + ":(RX)"],
                check=True,
                stdout=subprocess.DEVNULL,
            )
    scratch = folder / "scratch"
    scratch.write_bytes(bytes(32))
    for args in [("/grant", "*" + sid + ":(R,W)"), ("/setintegritylevel", "L")]:
        subprocess.run(
            [root / "System32/icacls.exe", scratch, *args], check=True, stdout=subprocess.DEVNULL
        )

    def hashes():
        return {p.name: digest(p) for p in folder.iterdir() if p != scratch}

    original = hashes()
    print("runtime", sys.version, original, flush=True)
    failures = []
    for mode in ("single", "net", "aggregate", "python", "math", "demand", "load"):
        for i in range(3):
            for identity in ["control"] if mode == "demand" else ["control", sid]:
                scratch.write_bytes(bytes(32))
                try:
                    trial(folder, identity, name, mode, follow=True)
                except RuntimeError as error:
                    if str(error) not in (
                        "worker startup",
                        "Unexpected job accounting",
                        "CPU gate",
                        "Winsock unavailable",
                    ):
                        raise
                    failures.append((mode, identity == "control", i, str(error)))
                    print("incomplete", mode, i, flush=True)
                    if original != hashes():
                        raise RuntimeError("staging mismatch")
                    continue
                if original != hashes() or scratch.read_bytes() != (
                    (folder / "input").read_bytes()[1:] if mode == "math" else bytes(32)
                ):
                    raise RuntimeError("staging mismatch")
    print("stable", failures)
    if failures:
        raise RuntimeError("incomplete trials")


if __name__ == "__main__":
    main(batch)
