"""Write numerical evidence from the live, fitted Wine decision tree."""

from pathlib import Path

from ml_workspace.comparison import read_manifest
from ml_workspace.errors import InvalidInput
from ml_workspace.inference_model import (
    EXPORT_NAME,
    TreeExport,
    bound_digests,
    parse_export,
    require_parity,
)


def log_tree_export(
    client, run_id: str, folder: Path, pipeline, training, validation, predicted, probabilities
) -> None:
    """Qualify the serialized tree on the same arrays used for recorded evaluation."""
    preprocessing, tree = pipeline.steps
    classifier = tree[1]
    if (
        preprocessing != ("preprocessing", "passthrough")
        or type(classifier).__name__ != "DecisionTreeClassifier"
        or classifier.n_outputs_ != 1
        or classifier.max_depth != 3
        or classifier.tree_.max_depth > 3
    ):
        raise InvalidInput("Unsupported fitted Wine tree.")
    state = classifier.tree_
    nodes = []
    for index in range(state.node_count):
        if state.children_left[index] == -1:
            nodes.append({"kind": "leaf", "probabilities": state.value[index, 0].tolist()})
        else:
            nodes.append(
                {
                    "kind": "branch",
                    "feature": int(state.feature[index]),
                    "threshold": float(state.threshold[index]),
                    "left": int(state.children_left[index]),
                    "right": int(state.children_right[index]),
                }
            )
    run = client.get_run(run_id)
    record = TreeExport.model_validate(
        {
            "format": "inference-model",
            "schema_version": 1,
            "family": "wine-decision-tree",
            "algorithm": "binary32-features-binary64-threshold-le-v1",
            "run_id": run_id,
            "dataset_version_id": run["dataset_version_id"],
            "dataset_digest": run["dataset_version"]["digest"],
            "artifact_digests": bound_digests(run),
            "features": read_manifest(run, client.artifact_bytes).features,
            "labels": pipeline.classes_.tolist(),
            "range_partition": "train",
            "training_ranges": [
                {"min": low, "max": high}
                for low, high in zip(
                    training.min(axis=0).tolist(), training.max(axis=0).tolist(), strict=True
                )
            ],
            "nodes": nodes,
        }
    )
    raw = (record.model_dump_json(indent=2) + "\n").encode("utf-8")
    require_parity(
        parse_export(raw), validation.tolist(), predicted.tolist(), probabilities.tolist()
    )
    destination = folder / EXPORT_NAME
    destination.write_bytes(raw)
    client.log_artifact(run_id, destination)
