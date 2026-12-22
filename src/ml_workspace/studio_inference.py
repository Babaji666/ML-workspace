"""Studio numerical exports. Only the training worker sees a live estimator."""

import csv
import math

from ml_workspace.errors import InvalidInput
from ml_workspace.inference_model import _tree_input
from ml_workspace.studio_recipes import EVIDENCE_NAME, MAX_EVIDENCE, MAX_MODEL, read_inputs

NAME = "studio-inference.v1.json"
REVISIONS = {
    "kmeans": "studio-kmeans-v1",
    "ridge": "studio-ridge-v1",
    "decision-tree": "studio-tree-v1",
}


def extract(model, recipe):
    if recipe == "ridge":
        scale, fit = model.steps[0][1], model.steps[1][1]
        return dict(
            mean=scale.mean_.tolist(),
            scale=scale.scale_.tolist(),
            weights=fit.coef_.tolist(),
            intercept=float(fit.intercept_),
        )
    tree = model.named_steps["classifier"].tree_
    nodes = []
    for i in range(tree.node_count):
        if tree.children_left[i] == -1:
            nodes.append({"p": tree.value[i, 0].tolist()})
        else:
            nodes.append(
                {
                    "feature": int(tree.feature[i]),
                    "threshold": float(tree.threshold[i]),
                    "left": int(tree.children_left[i]),
                    "right": int(tree.children_right[i]),
                }
            )
    return {"nodes": nodes}


def require(ok):
    if not ok:
        raise InvalidInput("Invalid Studio numerical evidence.")


def finite(x):
    return type(x) is float and math.isfinite(x)


def ridge(state, n):
    require(set(state) == {"mean", "scale", "weights", "intercept"} and finite(state["intercept"]))
    for name in ("mean", "scale", "weights"):
        vector = state[name]
        require(type(vector) is list and len(vector) == n and all(map(finite, vector)))
    require(min(state["scale"]) > 0)

    def predict(values):
        try:
            result = (
                math.fsum(
                    (x - m) / s * w
                    for x, m, s, w in zip(
                        values, state["mean"], state["scale"], state["weights"], strict=True
                    )
                )
                + state["intercept"]
            )
        except (ValueError, OverflowError) as exc:
            raise InvalidInput("Invalid numerical domain.") from exc
        require(finite(result))
        return dict(output_kind="regression", predicted_value=result)

    return predict


def classifier(state, n, labels, depth):
    nodes = state["nodes"]
    require(set(state) == {"nodes"} and type(nodes) is list and 0 < len(nodes) < 2 ** (depth + 1))
    seen = set()

    def check(i, level):
        require(type(i) is int and 0 <= i < len(nodes) and i not in seen and level <= depth)
        seen.add(i)
        node = nodes[i]
        if set(node) == {"p"}:
            p = node["p"]
            require(
                type(p) is list
                and len(p) == len(labels)
                and all(finite(v) and 0 <= v <= 1 for v in p)
                and abs(math.fsum(p) - 1) <= 1e-12
            )
        else:
            require(
                set(node) == {"feature", "threshold", "left", "right"}
                and type(node["feature"]) is int
                and 0 <= node["feature"] < n
                and finite(node["threshold"])
            )
            check(node["left"], level + 1)
            check(node["right"], level + 1)

    check(0, 0)
    require(len(seen) == len(nodes))

    def predict(values):
        rounded = list(map(_tree_input, values))
        node = nodes[0]
        while "p" not in node:
            node = nodes[
                node["left"] if rounded[node["feature"]] <= node["threshold"] else node["right"]
            ]
        p = node["p"]
        return dict(
            output_kind="classification",
            predicted_class=labels[p.index(max(p))],
            probabilities=[
                {"class": label, "value": v} for label, v in zip(labels, p, strict=True)
            ],
        )

    return predict


def reconcile(state, doc, matrix):
    n = len(doc["features"])
    if doc["recipe"] == "kmeans":
        from ml_workspace.studio_clusters import evaluator

        require(state == doc["state"])
        return evaluator(state)
    numeric = doc["recipe"] == "ridge"
    predict = (
        ridge(state, n)
        if numeric
        else classifier(state, n, doc["classes"], doc["parameters"]["max_depth"])
    )
    require(bool(doc["predictions"]))
    for row in doc["predictions"]:
        result = predict(matrix[row["index"]])
        if numeric:
            require(
                math.isclose(
                    result["predicted_value"], row["predicted"], rel_tol=1e-12, abs_tol=1e-12
                )
            )
        else:
            require(
                result["predicted_class"] == row["predicted"]
                and all(
                    abs(a["value"] - b) <= 1e-12
                    for a, b in zip(result["probabilities"], row["probabilities"], strict=True)
                )
            )
    return predict


def binding(doc, evaluation_digest):
    return dict(
        revision=REVISIONS[doc["recipe"]],
        run_id=doc["run_id"],
        dataset_digest=doc["dataset_digest"],
        model_digest=doc["model_digest"],
        evaluation_digest=evaluation_digest,
        features=doc["features"],
        target=doc["target"],
        preprocessing=doc["preprocessing"],
    )


class StudioAdapter:
    artifact_name = NAME
    evidence_names = ("model.pkl", EVIDENCE_NAME)

    def absence(self, service, run):
        from ml_workspace.service import STUDIO_KEY

        params = run["parameters"]
        if STUDIO_KEY in params and params.get("model") in REVISIONS:
            return "export_not_recorded"
        return None

    def load(self, service, run):
        try:
            return self._verified(service, run)
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            AttributeError,
            OverflowError,
            csv.Error,
            RecursionError,
        ) as exc:
            raise InvalidInput("Invalid Studio numerical export.") from exc

    def _verified(self, service, run):
        from ml_workspace.playground_models import Capabilities, Feature, PreparedModel
        from ml_workspace.prediction_explorer import _verified_bytes
        from ml_workspace.studio_comparison import parse, read_studio

        entries = {item["name"]: item for item in run["artifacts"]}
        artifact = entries[NAME]
        export = parse(_verified_bytes(service, artifact, MAX_EVIDENCE))
        state = export.pop("state")
        source = None

        def read(item, limit):
            nonlocal source
            data = _verified_bytes(service, item, limit)
            if item is run["dataset_version"]:
                source = data
            return data

        doc, _, _ = read_studio(service, run, read)
        require(export == binding(doc, entries[EVIDENCE_NAME]["digest"]))
        require(run["parameters"]["model"] == doc["recipe"])
        _verified_bytes(service, entries["model.pkl"], MAX_MODEL)
        matrix, _ = read_inputs(source, doc)
        predict = reconcile(state, doc, matrix)
        env = doc["environment"]
        if any(
            env.get(k) != v
            for k, v in {
                "platform": "win32",
                "python": "3.12.10",
                "numpy": "2.5.5",
                "scikit-learn": "1.9.1",
            }.items()
        ):
            return "recipe_unsupported"
        features = []
        for j, name in enumerate(doc["features"]):
            column = [
                matrix[i][j]
                for i in (
                    range(len(matrix)) if doc["task"] == "clustering" else doc["split"]["train"]
                )
            ]
            features.append(Feature(name, min(column), max(column)))
        return PreparedModel(
            family="studio-" + doc["recipe"],
            reference=f"mlw:run:{run['id']}:sha256:{artifact['digest']}:studio-inference:v1",
            digest=artifact["digest"],
            revision=export["revision"],
            features=tuple(features),
            classes=tuple(doc.get("classes", [])),
            capabilities=Capabilities(doc["task"], doc["task"] != "clustering"),
            predict=predict,
            fitted_artifact_name="model.pkl",
            studio={
                "target": doc["target"],
                "validation": doc["split"].get("validation", []),
                "model_digest": doc["model_digest"],
                "evaluation_digest": export["evaluation_digest"],
                "dataset_digest": doc["dataset_digest"],
            },
        )
