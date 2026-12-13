"""Disposable FP32 evaluation over fixed synthetic records inside the C1 Job Object."""

import argparse
import json
import os
import socket
import sys
import traceback
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "c1"))
from c2_batch_probe import REFERENCE, digest  # noqa: E402
from evaluate import PREFIX, Encoder, deny_network  # noqa: E402


def worker(folder, model):
    options = json.loads(os.environ["MLW_C3_QUALIFICATION"])
    site = Path(options.pop("site"))
    if not (site / "ml_workspace/build-manifest.json").is_file():
        raise ValueError("Use the disposable installed wheel.")
    sys.path.insert(0, str(site))
    from evaluate_c3 import config_identity, execute

    from ml_workspace.vector_index import BackendIdentity

    socket.socket = deny_network
    socket.create_connection = deny_network
    if digest(model) != REFERENCE:
        raise ValueError("The qualified FP32 artifact does not match.")
    encoder = Encoder(model)

    class Reference:
        query_prefix = PREFIX
        identity = BackendIdentity(
            REFERENCE,
            digest(model.parents[1] / "tokenizer.json"),
            "evidence-field-and-prefixed-query-v1",
            "cls",
            "l2",
            "native-tokenizer",
            "fp32",
            "whitespace-128-v1",
        )

        def count(self, text):
            return len(encoder.tokenizer.encode(text).ids)

        def embed(self, batch):
            return list(
                zip(
                    (item.key for item in batch),
                    encoder.embed([item.text for item in batch]),
                    strict=True,
                )
            )

    backend = Reference()
    if options["print_config"]:
        receipt = {"configuration": config_identity(backend)}
    else:
        part = "held-out" if options["review"] else "development"
        options["output"] = folder / part
        options["review"] = Path(options["review"]) if options["review"] else None
        execute(argparse.Namespace(**options), backend)
        receipt = {
            "evaluation": str(folder / part / "result.json"),
            "configuration": config_identity(backend),
        }
    (folder / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "measure":
        work = Path(sys.argv[2])
        try:
            worker(work, Path(sys.argv[3]))
        except Exception:
            (work / "error.log").write_text(traceback.format_exc())
            raise
    else:
        import resource_supervisor

        parser = argparse.ArgumentParser()
        parser.add_argument("output", type=Path)
        parser.add_argument("site", type=Path)
        parser.add_argument("--review", type=Path)
        parser.add_argument("--review-hash")
        parser.add_argument("--config-hash")
        parser.add_argument("--expectations-hash")
        parser.add_argument("--print-config", action="store_true")
        args = parser.parse_args()
        folder = args.output
        options = vars(args).copy()
        del options["output"]
        options["site"] = str(args.site.resolve(strict=True))
        options["review"] = str(args.review.resolve(strict=True)) if args.review else None
        os.environ["MLW_C3_QUALIFICATION"] = json.dumps(options)
        resource_supervisor.SOURCE = Path(__file__).resolve()
        resource_supervisor.run("measure", folder, resource_supervisor.MODELS["fp32"])
