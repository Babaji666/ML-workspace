"""Development selection and one-shot C1 held-out comparison. No application writes."""

import argparse
import gc
import hashlib
import json
import math
import random
import re
import sqlite3
import statistics
from collections import Counter
from pathlib import Path

from blind_review import validate_evidence_response
from evaluate import BASE, PREFIX, Encoder

DATA = Path("docs/c1/supplement-review.json")
HERE = Path(__file__)
MODELS = {"fp32": BASE / "model/onnx/model.onnx", "int8": BASE / "weights-int8.onnx"}
CHANNELS = ("literal", "relaxed", "fp32", "int8")
OUTCOME_DECISIONS = {
    "retrieve": "retrieve",
    "ambiguous": "clarify",
    "insufficient_evidence": "abstain",
}
WORDS = re.compile(r"[^\W_]+")
IDENTIFIER = re.compile(r"\b[DH]\d{2}-[A-Z]\b", re.I)
LOCK = Path("docs/c1/selection.lock.json")
JUDGMENTS = Path("docs/c1/judgments.lock.json")
RESULT = BASE / "supplement-holdout.json"


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def exclusive(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(value, file, ensure_ascii=False, indent=2, sort_keys=True)
        file.write("\n")


def tokens(text):
    return list(dict.fromkeys(WORDS.findall(text.casefold())))[:24]


def lexical(db, text, allowed, relaxed):
    words = tokens(text)
    if not words or not allowed:
        return []
    operator = " OR " if relaxed else " AND "
    expr = operator.join(f'"{w}"' for w in words)
    placeholders = ",".join("?" for _ in allowed)
    statement = (
        "SELECT id,title,detail FROM docs WHERE docs MATCH ? AND id IN ("
        + placeholders
        + ") ORDER BY bm25(docs,0,4,1),id"
    )
    found = db.execute(statement, (expr, *sorted(allowed)))
    minimum = min(2, len(words))
    return [
        i
        for i, t, d in found
        if not relaxed or len(set(words) & set(WORDS.findall((t + " " + d).casefold()))) >= minimum
    ][:50]


def scope(q, docs, links):
    allowed = set(docs)
    identifiers = [i.upper() for i in IDENTIFIER.findall(q)]
    if not identifiers:
        return allowed, None
    if len(identifiers) != 1 or identifiers[0] not in docs:
        return set(), []
    anchor = identifiers[0]
    neighbors = [i for i in links.get(anchor, []) if i in docs]
    # Exact-ID questions in this corpus request the linked record. A record in
    # the same family gains no authority without a recorded edge.
    return set(neighbors), sorted(neighbors)


def decision(q, docs, allowed, exact):
    if exact is not None:
        return ("retrieve" if exact else "abstain"), []
    normalized = " ".join(tokens(q)).removeprefix("find the ")
    duplicates = [i for i, d in docs.items() if " ".join(tokens(d["title"])) == normalized]
    if len(duplicates) > 1:
        return "clarify", sorted(duplicates)
    # Evidence-only retrieval never asserts a missing metric or an outcome
    # direction. These unsupported fact requests are classified conservatively.
    if re.search(
        r"\b(measured accuracy|overconfident|intercept|pca transform|"
        r"pass a patient overlap audit|test only site)\b",
        " ".join(WORDS.findall(q.lower())),
    ):
        return "abstain", []
    return ("retrieve" if allowed else "abstain"), []


def rrf(lex, dense):
    scores = Counter()
    for channel in (lex, dense):
        for rank, item in enumerate(channel, 1):
            scores[item] += 1 / (60 + rank)
    return sorted(scores, key=lambda item: (-scores[item], item))[:50]


def retrieve(data, split):
    docs = {d["id"]: d for d in data["records"] if d["split"] == split}
    queries = [q for q in data["queries"] if q["split"] == split]
    links = {}
    for edge in data["relationships"]:
        if edge["from"] in docs and edge["to"] in docs:
            links.setdefault(edge["from"], []).append(edge["to"])
    logs = []
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED,title,detail)")
        db.executemany(
            "INSERT INTO docs VALUES (?,?,?)",
            [(i, d["title"], d["detail"]) for i, d in docs.items()],
        )
        for q in queries:
            allowed, exact = scope(q["query"], docs, links)
            response, ambiguity_candidates = decision(q["query"], docs, allowed, exact)
            validate_evidence_response(response, ambiguity_candidates, allowed)
            rankings = {
                mode: exact
                if exact is not None
                else lexical(db, q["query"], allowed, mode == "relaxed")
                for mode in ("literal", "relaxed")
            }
            logs.append(
                {
                    "id": q["id"],
                    "family": q["family"],
                    "query": q["query"],
                    "decision": response,
                    "clarification_ids": ambiguity_candidates,
                    "scope": sorted(allowed),
                    "exact": exact,
                    "rankings": rankings,
                }
            )
    ids = sorted(docs)
    texts = [docs[i]["title"] + " · " + docs[i]["detail"] for i in ids]
    for model, path in MODELS.items():
        encoder = Encoder(path)
        # Same singleton geometry on both versions. INT8 remains diagnostic;
        # mixed-batch drift was separately established in resource qualification.
        vectors = {i: encoder.embed([t])[0] for i, t in zip(ids, texts)}
        for row in logs:
            if row["exact"] is not None:
                row["rankings"][model] = row["exact"]
                continue
            vector = encoder.embed([PREFIX + row["query"]])[0]
            scores = {i: float(vectors[i] @ vector) for i in row["scope"]}
            row["rankings"][model] = sorted(scores, key=lambda i: (-scores[i], i))[:50]
        del encoder
        gc.collect()
    return logs


def complete(order, roles):
    eligible = set(order)
    choices = [eligible & set(refs) for refs in roles.values()]

    def match(index, used):
        if index == len(choices):
            return True
        return any(match(index + 1, used | {i}) for i in choices[index] - used)

    return bool(choices) and match(0, set())


def measures(order, grades, roles):
    positives = sum(g > 0 for g in grades.values())
    ideal = sorted(grades.values(), reverse=True)

    def dcg(values):
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(values))

    actual = [grades.get(i, 0) for i in order]
    out = {}
    for k in (3, 5, 10):
        hits = sum(g > 0 for g in actual[:k])
        out[f"recall@{k}"] = hits / positives if positives else 0.0
        out[f"precision@{k}"] = hits / k
        denominator = dcg(ideal[:k])
        out[f"ndcg@{k}"] = dcg(actual[:k]) / denominator if denominator else 0.0
        if roles:
            out[f"complete@{k}"] = int(complete(order[:k], roles))
    out["mrr@10"] = next((1 / i for i, g in enumerate(actual[:10], 1) if g > 0), 0.0)
    out["irrelevant_top3"] = sum(g == 0 for g in actual[:3])
    out["returned_top3"] = min(3, len(order))
    return out


def summarize(rows, channels):
    return {
        channel: {
            metric: statistics.mean(
                row["metrics"][channel][metric] for row in rows if metric in row["metrics"][channel]
            )
            for metric in sorted({m for row in rows for m in row["metrics"][channel]})
        }
        for channel in channels
    }


def scored(logs, judgments, lex):
    for row in logs:
        judgment = judgments[row["id"]]
        row["rankings"]["hybrid"] = rrf(row["rankings"][lex], row["rankings"]["fp32"])
        for order in row["rankings"].values():
            validate_evidence_response(row["decision"], order, row["scope"])
        row["expected_decision"] = OUTCOME_DECISIONS[judgment["outcome"]]
        row["metrics"] = {
            name: measures(order, judgment["grades"], judgment.get("roles", {}))
            for name, order in row["rankings"].items()
        }
        row["complementary"] = bool(judgment.get("roles"))
        row["notes"] = judgment.get("notes", "")
        row["positive_top10"] = {
            c: [i for i in order[:10] if judgment["grades"].get(i, 0) > 0]
            for c, order in row["rankings"].items()
        }
        row["irrelevant_top3_ids"] = {
            c: [i for i in order[:3] if not judgment["grades"].get(i, 0)]
            for c, order in row["rankings"].items()
        }
    return logs


def intervals(eligible, n=2000):
    families = {
        family: [r for r in eligible if r["family"] == family]
        for family in sorted({r["family"] for r in eligible})
    }
    randomizer = random.Random(8451)
    draws = []
    for _ in range(n):
        rows = [r for f in randomizer.choices(list(families), k=len(families)) for r in families[f]]
        values = summarize(rows, CHANNELS + ("hybrid",))
        strongest = max(values[c]["ndcg@10"] for c in CHANNELS)
        strongest_set = max(values[c].get("complete@10", 0) for c in CHANNELS)
        draws.append(
            (
                values["hybrid"]["ndcg@10"] - values["literal"]["ndcg@10"],
                values["hybrid"]["ndcg@10"] - strongest,
                values["hybrid"].get("complete@10", 0) - strongest_set,
            )
        )
    return {
        name: [sorted(values)[50], sorted(values)[1949]]
        for name, values in zip(
            (
                "ndcg10_vs_literal",
                "ndcg10_vs_draw_best_individual",
                "complete10_vs_draw_best_individual",
            ),
            zip(*draws),
        )
    }


def identities():
    return {
        "corpus": digest(DATA),
        "scorer": digest(HERE),
        "encoder": digest(HERE.with_name("evaluate.py")),
        "response_contract": digest(HERE.with_name("blind_review.py")),
        "model_hashes": {name: digest(path) for name, path in MODELS.items()},
        "tokenizer": digest(BASE / "model/tokenizer.json"),
    }


def select():
    data = read(DATA)
    proposed = {
        q["id"]: {"outcome": q["outcome"], "grades": q["grades"]}
        for q in data["queries"]
        if q["split"] == "development"
    }
    logs = retrieve(data, "development")
    results = {}
    for lex in ("literal", "relaxed"):
        rows = scored(logs, proposed, lex)
        eligible = [r for r in rows if proposed[r["id"]]["outcome"] == "retrieve"]
        results[lex] = summarize(eligible, CHANNELS + ("hybrid",))
    lex = max(("literal", "relaxed"), key=lambda c: results[c]["hybrid"]["ndcg@10"])
    exclusive(
        LOCK,
        {
            "identity": identities(),
            "judgments_sha256": digest(JUDGMENTS),
            "selection_split": "development",
            "selected_lexical": lex,
            "dense": "fp32",
            "candidate_depth": 50,
            "rrf_k": 60,
            "token_cap": 128,
            "batch": 1,
            "development": results,
            "strongest_tie_order": CHANNELS,
        },
    )
    print("Frozen configuration", digest(LOCK), lex)


def holdout():
    lock = read(LOCK)
    assert lock["identity"] == identities() and lock["judgments_sha256"] == digest(JUDGMENTS)
    # Consume the one-time launch receipt before embedding any held-out records.
    exclusive(
        BASE / "supplement-holdout.receipt.json",
        {"selection_sha256": digest(LOCK), "judgments_sha256": digest(JUDGMENTS)},
    )
    judgments = {q["id"]: q for q in read(JUDGMENTS)["judgments"]}
    rows = scored(retrieve(read(DATA), "held_out"), judgments, lock["selected_lexical"])
    eligible = [r for r in rows if judgments[r["id"]]["outcome"] == "retrieve"]
    excluded = [r for r in rows if judgments[r["id"]]["outcome"] != "retrieve"]
    summary = summarize(eligible, CHANNELS + ("hybrid",))
    strongest = max(CHANNELS, key=lambda c: (summary[c]["ndcg@10"], summary[c]["recall@10"]))
    strongest_qualified = max(
        ("literal", "relaxed", "fp32"),
        key=lambda c: (summary[c]["ndcg@10"], summary[c]["recall@10"]),
    )
    result = {
        "selection_sha256": digest(LOCK),
        "judgments_sha256": digest(JUDGMENTS),
        "eligible": len(eligible),
        "excluded": len(excluded),
        "strongest_individual": strongest,
        "strongest_eligible_reference": strongest_qualified,
        "response_decision_matches": sum(r["decision"] == r["expected_decision"] for r in rows),
        "primary_metrics": summary,
        "paired_family_intervals": intervals(eligible),
        "separate_response_diagnostics": excluded,
        "individual_queries": rows,
    }
    exclusive(RESULT, result)
    print(
        json.dumps(
            {
                k: v
                for k, v in result.items()
                if k not in ("individual_queries", "separate_response_diagnostics")
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["select", "holdout"])
    args = parser.parse_args()
    select() if args.action == "select" else holdout()
