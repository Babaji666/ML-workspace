"""Produce a blind worksheet and freeze explicitly reviewed judgments."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path("docs/c1")
SOURCE = ROOT / "supplement-review.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def emit():
    data = load(SOURCE)
    queries = [q for q in data["queries"] if q["split"] == "held_out"]
    records = {r["id"]: r for r in data["records"] if r["split"] == "held_out"}
    worksheet = [
        "# C1 blind relevance review",
        "",
        "Review the six families below. All 24 listed sources are eligible for review.",
        "For each question, record a grade for each local candidate and any relevant",
        "source elsewhere in this packet. Use 0 for irrelevant, 1 for useful context",
        "and 2 for direct evidence. Choose retrieval, ambiguity or insufficient evidence.",
        "If more than one independent piece of evidence is needed, name each role and",
        "list the source IDs that can fill it. A single source cannot fill both roles.",
        "You can mark a question for discussion instead of guessing.",
        "",
        "Enter your judgments here or in the separate JSON worksheet. Return whichever",
        "format is easier. Example response format for an illustrative question:",
        "",
        "`X-Q1 — retrieve. X-A=2, X-B=1, X-C=0. Roles: result [X-A], provenance [X-B].`",
        "",
    ]
    for family in dict.fromkeys(q["family"] for q in queries):
        worksheet.extend(
            [
                f"## {family}",
                "",
                "| Source | Type | Title | Evidence |",
                "| --- | --- | --- | --- |",
            ]
        )
        for item in records.values():
            if item["family"] == family:
                worksheet.append(
                    f"| {item['id']} | {item['kind']} | {item['title']} | {item['detail']} |"
                )
        worksheet.append("")
        for edge in data["relationships"]:
            if edge["from"] in records and records[edge["from"]]["family"] == family:
                relation = edge["relation"].replace("_", " ")
                worksheet.append(f"Recorded relationship · {edge['from']} {relation} {edge['to']}.")
        worksheet.append("")
        for q in queries:
            if q["family"] == family:
                worksheet.extend(
                    [
                        f"**{q['id']}** · {q['query']}",
                        "",
                        "Outcome ____ · Grades ____ · Required roles ____",
                        "",
                    ]
                )
    (ROOT / "owner-blind-review.md").write_text("\n".join(worksheet), encoding="utf-8")
    response = {
        "corpus_sha256": digest(SOURCE),
        "reviewer": None,
        "judgments": [
            {"id": q["id"], "outcome": None, "grades": {}, "roles": {}, "notes": ""}
            for q in queries
        ],
    }
    (ROOT / "owner-judgments.template.json").write_text(
        json.dumps(response, indent=2) + "\n", encoding="utf-8"
    )


def validate_evidence_response(decision, evidence, scope, selected=None, assertions=()):
    """The disposable scorer emits evidence references and decisions only."""
    if decision not in {"retrieve", "clarify", "abstain"}:
        raise ValueError("Invalid response decision.")
    if len(evidence) != len(set(evidence)) or not set(evidence) <= set(scope):
        raise ValueError("Evidence exceeds the resolved scope.")
    if selected is not None or assertions:
        raise ValueError("This evaluator cannot select entities or emit factual assertions.")


def freeze(input_path, output_path):
    response = load(input_path)
    data = load(SOURCE)
    if (
        response["corpus_sha256"] != digest(SOURCE)
        or not str(response.get("reviewer") or "").strip()
    ):
        raise ValueError("Corpus digest and reviewer identity are required.")
    expected = {q["id"]: q["slice"] for q in data["queries"] if q["split"] == "held_out"}
    eligible = {r["id"] for r in data["records"] if r["split"] == "held_out"}
    judgments = response["judgments"]
    if len(judgments) != len(expected) or {q["id"] for q in judgments} != set(expected):
        raise ValueError("Supply one reviewed judgment per held-out question.")
    for q in judgments:
        outcome, grades, roles = q["outcome"], q["grades"], q["roles"]
        if outcome not in {"retrieve", "ambiguous", "insufficient_evidence"}:
            raise ValueError(f"Missing or invalid disposition for {q['id']}")
        if any(
            s not in eligible or type(g) is not int or g not in {0, 1, 2} for s, g in grades.items()
        ):
            raise ValueError(f"Invalid grades for {q['id']}")
        if outcome == "retrieve" and 2 not in grades.values():
            raise ValueError(f"No direct evidence specified for {q['id']}")
        if outcome == "retrieve" and expected[q["id"]] == "complementary" and len(roles) < 2:
            raise ValueError(f"Review at least two independent evidence roles for {q['id']}")
        if q.get("assertions") or q.get("selected_id") is not None:
            raise ValueError(f"Factual assertions or entity selections are invalid for {q['id']}")
        if outcome != "retrieve" and roles:
            raise ValueError(f"Abstention cannot require complete factual evidence for {q['id']}")
        if any(
            not role.strip()
            or not ids
            or len(ids) != len(set(ids))
            or any(grades.get(i, 0) < 1 for i in ids)
            for role, ids in roles.items()
        ):
            raise ValueError(f"Invalid evidence roles for {q['id']}")
    response["judgments"] = sorted(judgments, key=lambda q: q["id"])
    payload = (json.dumps(response, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    with output_path.open("xb") as target:
        target.write(payload)
    print(hashlib.sha256(payload).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", nargs=2, type=Path, metavar=("INPUT", "OUTPUT"))
    args = parser.parse_args()
    freeze(*args.freeze) if args.freeze else emit()
