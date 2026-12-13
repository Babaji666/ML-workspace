"""Optional disposable FP32 replay over the synthetic 10,000-run workspace."""

import json
import socket
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "c1"))
from c2_batch_probe import REFERENCE, digest  # noqa: E402
from evaluate import PREFIX, Encoder, deny_network  # noqa: E402


def worker(folder, model, site):
    # Resolve only the previously built disposable wheel and environment.
    assert (site / "ml_workspace/build-manifest.json").is_file()
    sys.path.insert(0, str(site))
    from measure_c2 import workspace_benchmark

    from ml_workspace.vector_index import BackendIdentity

    socket.socket = deny_network
    socket.create_connection = deny_network
    assert digest(model) == REFERENCE
    encoder = Encoder(model)

    class Reference:
        identity = BackendIdentity(
            REFERENCE,
            digest(model.parents[1] / "tokenizer.json"),
            "title-detail-and-explicit-query-prefix-v1",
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

    result = workspace_benchmark(folder, Reference(), PREFIX)
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    import os
    import traceback

    if sys.argv[1] == "measure":
        folder = Path(sys.argv[2])
        try:
            worker(folder, Path(sys.argv[3]), Path(os.environ["MLW_C2_DISPOSABLE_SITE"]))
        except Exception:
            (folder / "error.log").write_text(traceback.format_exc())
            raise
    else:
        import resource_supervisor

        os.environ["MLW_C2_DISPOSABLE_SITE"] = str(Path(sys.argv[2]).resolve(strict=True))
        resource_supervisor.SOURCE = Path(__file__).resolve()
        resource_supervisor.run("measure", Path(sys.argv[1]), resource_supervisor.MODELS["fp32"])
