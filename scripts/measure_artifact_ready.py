"""Launch an artifact measurement cell against a disposable workspace clone."""

import argparse
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from measure_attribution import connection, emit
from qualify_scheduling import conditions

PORT = 18846


def main(seed, build, block, count, compact, activation):
    emit(
        event="artifact_environment",
        build=build,
        block=block,
        moment="start",
        conditions=conditions(),
    )
    with TemporaryDirectory(prefix="mlw-artifact-repeat-") as temporary:
        root = Path(temporary) / "copy"
        shutil.copytree(seed, root, ignore=shutil.ignore_patterns(".serve.lock"))
        with connection(root, PORT, "loopback", False) as client:
            summaries = client.get("/api/v1/runs?limit=100").raise_for_status().json()["items"]
            target = next(
                run["id"]
                for run in summaries
                if run["parameters"].get("model") == "tree" and not run["parent_run_id"]
            )
            subprocess.run(
                [
                    "node",
                    "scripts/measure_artifact_ready.cjs",
                    f"http://127.0.0.1:{PORT}",
                    target,
                    build,
                    str(block),
                    str(count),
                    "compact" if compact else "full",
                    activation,
                ],
                check=True,
            )
    emit(
        event="artifact_environment",
        build=build,
        block=block,
        moment="end",
        conditions=conditions(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("seed", type=Path)
    parser.add_argument("build")
    parser.add_argument("block", type=int)
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--compact", action="store_true")
    parser.add_argument("--activation", choices=("direct", "in-app"), default="direct")
    args = parser.parse_args()
    main(args.seed.resolve(), args.build, args.block, args.trials, args.compact, args.activation)
