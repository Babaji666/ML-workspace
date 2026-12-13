"""Replay fixed and length-aware FP32 batches in the C1 disposable Job Object."""

import hashlib
import json
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "c1"))
from evaluate import Encoder, deny_network, np  # noqa: E402
from resource_supervisor import MODELS  # noqa: E402

REFERENCE = "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35"


def digest(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def worker(folder, model):
    socket.socket = deny_network
    socket.create_connection = deny_network
    assert digest(model) == REFERENCE
    started = time.perf_counter()
    encoder = Encoder(model)
    ready = time.perf_counter() - started
    rng = np.random.default_rng(3857)
    vocabulary = "validation training data sample test results model split score".split()
    assert all(len(encoder.tokenizer.encode(word).ids) == 3 for word in vocabulary)
    texts = [
        f"Recorded evidence {i} " + " ".join(rng.choice(vocabulary, [5, 98, 26, 58][i % 4]))
        for i in range(96)
    ]
    lengths = [sum(t.attention_mask) for t in encoder.tokenizer.encode_batch(texts)]
    assert max(lengths) <= 128
    try:
        encoder.embed(["validation " * 128])
    except ValueError:
        pass
    else:
        raise AssertionError("Oversized model input was accepted")

    def replay(order):
        batches = [order[i : i + 16] for i in range(0, len(order), 16)]
        slots = sum(len(batch) * max(lengths[i] for i in batch) for batch in batches)
        output = np.empty((len(texts), 384), dtype=np.float32)
        began = time.perf_counter()
        worst = 0
        for batch in batches:
            before = time.perf_counter()
            output[batch] = encoder.embed([texts[i] for i in batch])
            worst = max(worst, time.perf_counter() - before)
        return output, {
            "seconds": time.perf_counter() - began,
            "padding_tokens": slots - sum(lengths),
            "longest_batch_seconds": worst,
        }

    fixed = list(range(len(texts)))
    by_length = sorted(fixed, key=lengths.__getitem__)
    encoder.embed([texts[0]])
    timings = {"fixed": [], "length_aware": []}
    outputs = {}
    for name in ("fixed", "length_aware", "length_aware", "fixed"):
        outputs[name], metrics = replay(fixed if name == "fixed" else by_length)
        timings[name].append(metrics)
    component = float(abs(outputs["fixed"] - outputs["length_aware"]).max())
    cosine = float(abs(1 - (outputs["fixed"] * outputs["length_aware"]).sum(axis=1)).max())

    # A cooperative stop is observed at batch return. The Job Object
    # independently owns termination if the worker exceeds its deadline.
    cancellations = {}
    for name, order in (("fixed", fixed), ("length_aware", by_length)):
        batches = [order[i : i + 16] for i in range(0, len(order), 16)]
        batch = max(batches, key=lambda ids: max(lengths[i] for i in ids))
        sent = threading.Event()
        stamps = []

        def request():
            stamps.append(time.perf_counter())
            sent.set()

        timer = threading.Timer(0.01, request)
        timer.start()
        encoder.embed([texts[i] for i in batch])
        returned = time.perf_counter()
        timer.join()
        assert sent.is_set() and stamps[0] <= returned
        cancellations[name] = (returned - stamps[0]) * 1000

    result = {
        "model_sha256": REFERENCE,
        "providers": encoder.engine.get_providers(),
        "intra_op_threads": encoder.engine.get_session_options().intra_op_num_threads,
        "tokenizer_sha256": digest(Path(".cache/c1/model/tokenizer.json")),
        "startup_seconds": ready,
        "token_lengths": lengths,
        "batch_size": 16,
        "matched": timings,
        "component_error": component,
        "cosine_error": cosine,
        "parity": component <= 0.0001 and cosine <= 0.00001,
        "cooperative_cancellation_ms": cancellations,
    }
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    assert result["parity"]


if __name__ == "__main__":
    if sys.argv[1] == "measure":
        try:
            worker(Path(sys.argv[2]), Path(sys.argv[3]))
        except Exception:
            import traceback

            (Path(sys.argv[2]) / "error.log").write_text(traceback.format_exc())
            raise
    else:
        import resource_supervisor

        resource_supervisor.SOURCE = Path(__file__).resolve()
        resource_supervisor.run("measure", Path(sys.argv[1]), MODELS["fp32"])
