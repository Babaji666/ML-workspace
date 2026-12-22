"""All-observation K-Means v1. Assignment positions are snapshot row indices."""

import math
from collections import Counter

from ml_workspace.errors import InvalidInput
from ml_workspace.studio_recipes import read_inputs

SILHOUETTE_LIMIT = 1000


def ari(a, b):
    def pairs(seq):
        return sum(n * (n - 1) // 2 for n in Counter(seq).values())

    n = len(a) * (len(a) - 1) // 2
    x, y = pairs(a), pairs(b)
    joint = pairs(zip(a, b, strict=True))
    denom = n * (x + y) - 2 * x * y
    return 2 * (n * joint - x * y) / denom if denom else 1.0


def evaluator(state):
    def predict(row):
        z = [(x - m) / s for x, m, s in zip(row, state["mean"], state["scale"], strict=True)]
        distances = [math.dist(z, c) for c in state["centers"]]
        if not all(map(math.isfinite, distances)):
            raise InvalidInput("Non-finite distance.")
        best = min(distances)
        return dict(output_kind="clustering", cluster=distances.index(best), distance=best)

    return predict


def check(ok):
    if not ok:
        raise InvalidInput("Inconsistent K-Means evidence.")


def summary(matrix, c, state, iterations, env, silhouette):
    k = c["parameters"]["n_clusters"]
    centers = state["centers"]
    mean, scale = state["mean"], state["scale"]
    check(len(centers) == k and set(state) == {"mean", "scale", "centers"})
    for vec in [mean, scale, *centers]:
        check(
            len(vec) == len(c["features"])
            and all(type(x) is float and math.isfinite(x) for x in vec)
        )
    check(all(s > 0 for s in scale))
    check(type(iterations) is int and 1 <= iterations <= 300)
    check(
        isinstance(env, dict)
        and all(
            isinstance(env.get(key), str) and env[key]
            for key in ("platform", "python", "scikit-learn", "numpy", "ml-workspace-local")
        )
    )
    check(
        (silhouette is None and len(matrix) > SILHOUETTE_LIMIT)
        or (type(silhouette) is float and -1 <= silhouette <= 1 and len(matrix) <= SILHOUETTE_LIMIT)
    )
    predict = evaluator(state)
    rows = [predict(row) for row in matrix]
    assignments = [r["cluster"] for r in rows]
    sizes = Counter(assignments)
    if len(sizes) != k:
        raise InvalidInput(f"Requested {k} clusters but realized {len(sizes)}. Reduce k.")
    inertia = math.fsum(r["distance"] ** 2 for r in rows)
    check(math.isfinite(inertia))
    original = [
        [m + s * v for m, s, v in zip(mean, scale, center, strict=True)] for center in centers
    ]
    check(all(math.isfinite(v) for row in original for v in row))
    return dict(
        schema_version=1,
        recipe_revision=1,
        task="clustering",
        recipe="kmeans",
        preprocessing="standard scaling",
        features=c["features"],
        target=None,
        seed=c["seed"],
        parameters=c["parameters"],
        split={"fit": list(range(len(matrix)))},
        environment=env,
        requested=k,
        realized=len(sizes),
        iterations=iterations,
        state=state,
        centroids=original,
        axes=[row[:2] for row in matrix],
        sizes=[sizes[i] for i in range(k)],
        assignments=assignments,
        metrics={"inertia": inertia, "silhouette": silhouette},
    )


def train(matrix, c, report, env):
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    report({"phase": "fitting"})
    k = c["parameters"]["n_clusters"]
    if len(matrix) <= k or len(set(map(tuple, matrix))) < k:
        raise InvalidInput(
            f"Requested {k} clusters. Use k below row count and at most the distinct row count."
        )
    scale = StandardScaler()
    fit = KMeans(
        n_clusters=k,
        random_state=c["seed"],
        init="k-means++",
        algorithm="lloyd",
        n_init=10,
        max_iter=300,
        tol=1e-4,
    )
    z = scale.fit_transform(matrix)
    labels = fit.fit_predict(z)
    report({"phase": "evaluating"})
    realized = len(set(labels))
    if realized != k:
        raise InvalidInput(f"Requested {k} clusters but realized {realized}. Reduce k.")
    state = dict(
        mean=scale.mean_.tolist(),
        scale=scale.scale_.tolist(),
        centers=fit.cluster_centers_.tolist(),
    )
    score = (
        float(silhouette_score(z, labels, working_memory=8))
        if len(matrix) <= SILHOUETTE_LIMIT
        else None
    )
    doc = summary(matrix, c, state, int(fit.n_iter_), env, score)
    check(
        doc["assignments"] == labels.tolist()
        and math.isclose(doc["metrics"]["inertia"], fit.inertia_, rel_tol=1e-9, abs_tol=1e-10)
    )
    return doc, Pipeline([("scale", scale), ("kmeans", fit)])


def validate(raw, c, doc):
    from ml_workspace.studio_training import encode

    matrix, _ = read_inputs(raw, c)
    try:
        expected = summary(
            matrix,
            c,
            doc["state"],
            doc["iterations"],
            doc["environment"],
            doc["metrics"]["silhouette"],
        )
        check(encode(expected) == encode(doc))
    except (ValueError, KeyError, TypeError, ArithmeticError, IndexError) as exc:
        raise InvalidInput("Invalid clustering evidence.") from exc
    return matrix
