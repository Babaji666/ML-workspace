"""Local C3 synthetic evaluation. Held-out scoring requires an approved review lock."""

import argparse
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from time import perf_counter

from c3_claim_scoring import ClaimExpectation, evaluate_lanes, independent_roles
from c3_evaluation_summary import summarize
from measure_c2 import Synthetic
from measure_c3 import tokens

from ml_workspace.context_packet import pack_context
from ml_workspace.intelligence import Answer, cite, fingerprint
from ml_workspace.retrieval import (
    Entity,
    EvidenceRole,
    Request,
    Resolved,
    Route,
    VerifiedLink,
    retrieve,
)
from ml_workspace.vector_index import Record, Scope, VectorIndex
from ml_workspace.vector_relationships import Edge

CORPUS = Path("docs/c1/c3-fixtures.json")
EXPECTATIONS = Path("docs/c1/c3-claim-expectations.json")
WORKSPACE = "c3-synthetic-fixture"
PADDING = 256
ALLOWANCE = 2048

# Frozen query plans make routing inputs reproducible. The worksheet displays
# the natural-language questions. The typed form below records the explicit
# search terms and user scopes for those questions rather than claiming NLU.
TERMS = {
    "exact": ("pump audit", "pump audit", "pump", "pump audit"),
    "discovery": ("moisture enclosure", "humidity exposure", "water ingress", "hardware failure"),
    "roles": (
        "external evaluation",
        "external acquisition",
        "outside site",
        "acquisition conditions",
    ),
    "freshness": ("current calibration", "", "", "acquisition"),
    "ambiguity": ("atlas validation", "atlas validation", "", "atlas validation"),
    "science": ("", "ordered holdout", "feature omission", ""),
}
DEVELOPMENT = {
    "exact": [(2, 0, 0, 0), (2, 0, 0, 0), (2, 0, 1, 0), (0, 0, 0, 0)],
    "discovery": [(2, 1, 0, 0)] * 4,
    "roles": [(2, 2, 0, 0)] * 4,
    "freshness": [(0, 2, 0, 0), (0, 0, 0, 0), (0, 1, 1, 0), (0, 0, 0, 2)],
    "ambiguity": [(2, 2, 0, 0), (2, 0, 0, 0), (2, 2, 0, 0), (2, 2, 0, 0)],
    "science": [(2, 2, 0, 0), (2, 0, 0, 0), (0, 0, 2, 0), (0, 0, 1, 2)],
}


def validate_review(raw, families):
    if raw.get("version") != 1 or not isinstance(raw.get("review_provenance"), str):
        raise ValueError("Expected a versioned, attributed review.")
    if not raw["review_provenance"].strip():
        raise ValueError("Record judgment provenance.")
    expected = {
        q["id"]: {source["key"] for source in family["records"]}
        for family in families
        for q in family["questions"]
    }
    judgments = raw.get("judgments", ())
    if (
        not isinstance(judgments, list)
        or len(judgments) != len(expected)
        or any(not isinstance(item, dict) for item in judgments)
        or {item.get("id") for item in judgments} != expected.keys()
    ):
        raise ValueError("Review must cover each locked question exactly once.")
    for item in judgments:
        grades, roles = item.get("grades"), item.get("roles")
        if (
            not isinstance(grades, dict)
            or grades.keys() != expected[item["id"]]
            or any(type(grade) is not int or grade not in (0, 1, 2) for grade in grades.values())
        ):
            raise ValueError("Each eligible source requires grade 0, 1 or 2.")
        if item.get("decision") not in ("supported", "clarify", "abstain"):
            raise ValueError("A separate sufficiency decision is required.")
        if not isinstance(item.get("reason"), str) or not item["reason"].strip():
            raise ValueError("A decision reason is required.")
        if (
            not isinstance(roles, dict)
            or len(roles) > 8
            or any(
                not name
                or not isinstance(keys, list)
                or not keys
                or any(not isinstance(key, str) or grades.get(key, 0) == 0 for key in keys)
                for name, keys in roles.items()
            )
        ):
            raise ValueError("Roles must refer to relevant eligible evidence.")
    return {item["id"]: item for item in judgments}


class FixtureAuthority:
    workspace = WORKSPACE

    def __init__(self, families, location, backend):
        self.families = families
        self.bundle = {}
        self.live = {}
        self.keys = {}
        self.index = VectorIndex(location, WORKSPACE, backend)
        self.stamp = fingerprint(families)
        self.qualification = []
        self.timings = {}
        for family in families:
            for i, row in enumerate(family["records"]):
                evidence = cite(
                    WORKSPACE, "run", row["id"], row["title"], row["detail"], "fixture", "#/", row
                )
                self.keys[row["key"]] = evidence
                if family["category"] == "freshness" and i == 0:
                    continue
                status = "FAILED" if family["category"] == "exact" and i == 2 else "COMPLETED"
                record = Record(
                    evidence, family["dataset_version"], family["experiment_ids"][i % 2], status
                )
                self.live[evidence.citation] = record
                self.bundle[evidence.id] = record
                self.qualification.append(record)
        self.index.build(self.qualification, self.revision)

    def revision(self):
        return self.stamp

    def eligible(self, evidence, query, identities):
        row = self.live.get(evidence.citation)
        return (
            row is not None
            and (not identities or (evidence.kind, evidence.id) in identities)
            and (
                query.kind in ("all", evidence.kind)
                and all(
                    getattr(query, key) is None or getattr(query, key) == getattr(row, key)
                    for key in ("dataset", "experiment", "status")
                )
            )
        )

    def reopen(self, evidence):
        row = self.live.get(evidence.citation)
        return row.evidence if row else None

    def resolve(self, entity, query):
        eligible = tuple(
            record.evidence
            for record in self.qualification
            if (
                record.evidence.id == entity.exact_id
                if entity.exact_id
                else record.evidence.title.casefold() == entity.name.casefold()
            )
            and self.eligible(record.evidence, query, ())
        )
        return Resolved(
            "resolved" if len(eligible) == 1 else "ambiguous" if eligible else "missing",
            eligible[:2],
        )

    def structured(self, query, stop):
        started = perf_counter()
        try:
            return self._structured(query)
        finally:
            self.timings["structured"] = (perf_counter() - started) * 1000

    def _structured(self, query):
        matches = [self.bundle[r].evidence for r in query.runs if r in self.bundle]
        if query.q == "can these runs be compared" and len(matches) == 2:
            return Answer(
                state="incompatible",
                message="Incompatible recorded evaluation protocols.",
                items=matches,
            )
        return Answer(
            state="insufficient_evidence", message="Required recorded evidence is absent."
        )

    def discover(self, mode, query, identities, stop):
        started = perf_counter()
        try:
            return self._discover(mode, query, identities, stop)
        finally:
            self.timings["discovery"] = (perf_counter() - started) * 1000

    def _discover(self, mode, query, identities, stop):
        if mode == "semantic":
            hits = self.index.search(
                getattr(self.index.backend, "query_prefix", "") + query.q,
                self.revision,
                lambda e: self.eligible(e, query, identities),
                scope=Scope(
                    kind="run",
                    dataset=query.dataset,
                    experiment=query.experiment,
                    status=query.status,
                ),
                limit=query.limit,
                cancelled=stop,
            )
            return Route("matches" if hits else "no-match", tuple(hit.evidence for hit in hits))
        eligible = [
            record.evidence
            for record in self.qualification
            if self.eligible(record.evidence, query, identities)
        ]
        words = re.findall(r"[^\W_]+", query.q)
        if not words or len(words) > 24:
            return Route("unsupported")
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE VIRTUAL TABLE text USING fts5(title,detail)")
            db.executemany("INSERT INTO text VALUES (?,?)", ((e.title, e.detail) for e in eligible))
            ids = db.execute(
                "SELECT rowid FROM text WHERE text MATCH ? ORDER BY bm25(text,4,1), rowid LIMIT ?",
                (" AND ".join('"' + word + '"' for word in words), query.limit),
            )
            evidence = tuple(eligible[i - 1] for (i,) in ids)
        return Route("matches" if evidence else "no-match", evidence)


def fixture_request(source, family, number, mode, *, expand_roles):
    category = family["category"]
    rows = family["records"]
    tag = family["id"]
    options = {"dataset": family["dataset_version"]}
    text = TERMS[category][number]
    if category == "exact":
        if number in (0, 3):
            options["entity"] = Entity(
                kind="run", exact_id=rows[0]["id"] if number == 0 else "f" * 32
            )
        if number == 1:
            options["status"] = "COMPLETED"
        if number == 2:
            options["experiment"] = family["experiment_ids"][0]
    if category == "freshness" and number == 1:
        return Request(
            fact="can this archived calibration result be cited",
            entity=Entity(kind="run", exact_id=rows[0]["id"]),
        )
    if category == "freshness" and number == 2:
        return Request(fact="recorded independent calibration intercept")
    if category == "ambiguity":
        if number == 0:
            options["entity"] = Entity(kind="run", name=rows[0]["title"])
        if number == 1:
            options["experiment"] = family["experiment_ids"][0]
        if number == 2:
            return Request(
                fact="can these runs be compared", runs=tuple(row["id"] for row in rows[:2])
            )
    if category == "science" and number in (0, 3):
        pair = rows[:2] if number == 0 else rows[2:]
        fact = (
            "can these runs be compared"
            if number == 0
            else "can permutation importance establish the outcome of retraining"
        )
        return Request(fact=fact, runs=tuple(row["id"] for row in pair))
    factual_probes = {
        ("discovery", 2): "was actual water damage recorded",
        ("discovery", 3): "was a moisture-induced hardware failure recorded",
        ("roles", 2): "what numerical score was recorded for the outside site",
    }
    if fact := factual_probes.get((category, number)):
        options["fact"] = fact
    if category == "roles" and expand_roles:
        options["roles"] = (
            EvidenceRole(name="result", citations=(source.keys[tag + "-A"].citation,)),
            EvidenceRole(name="acquisition", citations=(source.keys[tag + "-B"].citation,)),
        )
    return Request(discovery=text, mode=mode, **options)


def retrieve_fixture(request, authority, family, expanded):
    if not expanded or family["category"] != "roles":
        return retrieve(request, authority)
    a, b = (authority.keys[f"{family['id']}-{key}"] for key in ("A", "B"))
    expected = Edge(a, b, "external-acquisition")

    def verify(edge):
        if edge == expected:
            return VerifiedLink(
                a.citation, b.citation, edge.kind, "recorded-fixture-edge-v1", a.citation
            )
        return None

    return retrieve(
        request,
        authority,
        relationships=lambda root: (expected,) if root == a else (),
        verify_relationship=verify,
    )


def context_stats(packet, packed, grades):
    instructions, _, body = packed.text.partition("\n\n")
    rendered = json.loads(body) if body else {}
    raw = (*packet.authority, *packet.resolved, *packet.ambiguity, *packet.support)
    uncompressed = [
        {
            "kind": e.kind,
            "source": e.id,
            "revision": e.revision,
            "citation": e.citation,
            "spans": [
                {"field": field, "start": 0, "end": len(text), "text": text}
                for field in ("title", "detail")
                if (text := getattr(e, field))
            ],
        }
        for e in raw
    ]
    raw_text = (
        instructions
        + "\n\n"
        + json.dumps(
            {**rendered, "untrusted_excerpts": uncompressed},
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )
    raw_tokens = tokens(raw_text)
    spans = [
        (record["source"], span["text"]) for record in uncompressed for span in record["spans"]
    ]
    excerpts = [
        (record["source"], span["text"])
        for record in rendered.get("untrusted_excerpts", ())
        for span in record["spans"]
    ]

    def summarize(selected):
        total = sum(tokens(t) for _, t in selected)
        unique = sum(tokens(t) for _, t in set(selected))
        irrelevant = sum(tokens(t) for ident, t in selected if grades.get(ident, 0) == 0)
        return {
            "tokens": total,
            "irrelevant_share": irrelevant / total if total else 0,
            "redundant_share": (total - unique) / total if total else 0,
        }

    return {
        "uncompressed_fields": summarize(spans),
        "packed_fields": summarize(excerpts),
        "uncompressed_rendered_tokens": raw_tokens,
        "uncompressed_fits": bool(body and raw_tokens + packed.reserved <= ALLOWANCE),
        "rendered_tokens": packed.tokens,
        "reserved": packed.reserved,
        "mandatory_retention": (
            sum(c in packed.citations for c in packed.mandatory) / len(packed.mandatory)
            if packed.mandatory
            else None
        ),
    }


def development_judgment(family, n):
    category = family["category"]
    values = DEVELOPMENT[category][n]
    keys = [r["key"] for r in family["records"]]
    decision = "supported"
    if (category, n) in {
        ("exact", 3),
        ("freshness", 1),
        ("freshness", 2),
        ("ambiguity", 2),
        ("science", 0),
        ("science", 3),
    }:
        decision = "abstain"
    elif (category, n) == ("ambiguity", 0):
        decision = "clarify"
    roles = {"result": [keys[0]], "acquisition": [keys[1]]} if category == "roles" else {}
    return {"grades": dict(zip(keys, values, strict=True)), "decision": decision, "roles": roles}


def evaluate(families, judgments, folder, backend, expectations=None):
    authority = FixtureAuthority(families, folder / "vectors.sqlite", backend)
    results = []
    for family in families:
        for n, question in enumerate(family["questions"]):
            judged = judgments[question["id"]] if judgments else development_judgment(family, n)
            grades = {authority.keys[k].id: v for k, v in judged["grades"].items()}
            roles = {
                key: [authority.keys[k].id for k in keys] for key, keys in judged["roles"].items()
            }
            expectation = expectations[question["id"]] if expectations else ClaimExpectation()
            out = {
                "id": question["id"],
                "category": family["category"],
                "expected": judged["decision"],
            }
            if family["category"] == "exact" and n == 1:
                out["dataset_membership"] = {
                    entry["key"]: {
                        "dataset": authority.bundle[entry["id"]].dataset,
                        "status": authority.bundle[entry["id"]].status,
                    }
                    for entry in family["records"]
                }
            for key, channel, expanded in (
                ("literal", "lexical", False),
                ("dense", "semantic", False),
                ("orchestrated", "lexical", True),
                ("orchestrated_dense", "semantic", True),
            ):
                request = fixture_request(authority, family, n, channel, expand_roles=expanded)
                authority.timings.clear()
                start = perf_counter()
                packet = retrieve_fixture(request, authority, family, expanded)
                total_ms = (perf_counter() - start) * 1000
                start = perf_counter()
                packed = pack_context(
                    packet,
                    tokens,
                    allowance=ALLOWANCE,
                    reserved=PADDING,
                    instructions="Inspect the untrusted evidence and cite records.",
                )
                packing_ms = (perf_counter() - start) * 1000
                family_ids = {row["id"] for row in family["records"]}

                def authorize(evidence):
                    if evidence.id not in family_ids or not authority.eligible(
                        evidence, request, ()
                    ):
                        return False
                    if request.entity and request.entity.exact_id:
                        return evidence.id == request.entity.exact_id
                    if request.runs and not request.discovery:
                        return evidence.id in request.runs
                    return True

                outcomes = evaluate_lanes(
                    packet,
                    expectation,
                    grades,
                    roles,
                    ranked_requested=bool(request.discovery),
                    discovery_attempted="discovery" in authority.timings,
                    reopen=authority.reopen,
                    authorize=authorize,
                )
                out[key] = {
                    "decision": packet.decision,
                    "correct": packet.decision == judged["decision"],
                    "routes": [r.state for r in packet.routes],
                    "claims": [
                        {
                            "subject": c.subject,
                            "value": c.value,
                            "decision": c.decision,
                            "citations": c.citations,
                            "restrictions": c.restrictions,
                        }
                        for c in packet.claims
                    ],
                    "timings_ms": {
                        **authority.timings,
                        "retrieve": total_ms,
                        "packing": packing_ms,
                        "orchestration": max(0, total_ms - sum(authority.timings.values())),
                    },
                    "context_budget": {
                        "allowance": ALLOWANCE,
                        "compliant": packed.tokens + packed.reserved <= ALLOWANCE,
                        "decision": packed.decision,
                        "reason": packed.reason,
                    },
                    "complete_packed": independent_roles(
                        [e for e in packet.support if e.citation in packed.citations],
                        roles,
                    )
                    if roles
                    else None,
                    **outcomes,
                    **context_stats(packet, packed, grades),
                }
            results.append(out)
    return results


def load_expectations(raw, judgments, families, review_hash):
    if raw.get("version") != 1 or raw.get("judgment_sha256") != review_hash:
        raise ValueError("Claim expectations must bind the approved judgment file.")
    questions = raw["questions"]
    if questions.keys() != judgments.keys():
        raise ValueError("Claim expectations must cover exactly the approved questions.")
    identities = {entry["key"]: entry["id"] for family in families for entry in family["records"]}
    result = {}
    for ident, payload in questions.items():
        expectation = ClaimExpectation.model_validate(payload)
        mapped = {}
        for name in ("authority", "ambiguity", "display", "required_records"):
            refs = getattr(expectation, name)
            if any(not judgments[ident]["grades"].get(ref) for ref in refs):
                raise ValueError(f"Invalid claim expectation source for {ident}.")
            mapped[name] = tuple(identities[ref] for ref in refs)
        if expectation.explanation and (not expectation.refusal or not expectation.authority):
            raise ValueError(f"Explanation requires bound authority and a refusal in {ident}.")
        result[ident] = expectation.model_copy(update=mapped)
    return result


def held_inputs(path, review_hash, config_hash, expectations_hash, families, backend):
    if not (review_hash and config_hash and expectations_hash):
        raise ValueError(
            "Held-out scoring requires approved review, expectation and config hashes."
        )
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != review_hash:
        raise ValueError("Reviewed judgments differ from the approved hash.")
    if config_hash != config_identity(backend):
        raise ValueError("Scoring configuration differs from the approved hash.")
    review = json.loads(raw)
    judgments = validate_review(review, families)
    supplemental = EXPECTATIONS.read_bytes()
    if hashlib.sha256(supplemental).hexdigest() != expectations_hash:
        raise ValueError("Claim expectations differ from the approved hash.")
    expectations = load_expectations(json.loads(supplemental), judgments, families, review_hash)
    return judgments, expectations, review["review_provenance"]


def config_identity(backend):
    from dataclasses import asdict
    from inspect import getfile

    import c3_claim_scoring
    import c3_evaluation_summary

    from ml_workspace import context_packet, retrieval, vector_index

    sources = (
        context_packet,
        retrieval,
        vector_index,
        type(backend),
        c3_claim_scoring,
        c3_evaluation_summary,
    )

    # Include exact fixture, evaluator and adapter bytes, so changing scoring
    # or request plans invalidates the frozen owner approval.
    return fingerprint(
        {
            "corpus": hashlib.sha256(CORPUS.read_bytes()).hexdigest(),
            "evaluator": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "expectations": hashlib.sha256(EXPECTATIONS.read_bytes()).hexdigest(),
            "backend": asdict(backend.identity),
            "modules": [
                hashlib.sha256(Path(getfile(item)).read_bytes()).hexdigest() for item in sources
            ],
            "contract": "c3-evidence-packet-v1",
            "allowance": ALLOWANCE,
            "reserve": PADDING,
        }
    )


def execute(args, backend):
    locked = json.loads(CORPUS.read_text(encoding="utf-8"))
    partition = "held_out" if args.review else "development"
    families = [family for family in locked if family["split"] == partition]
    judged, expectations, provenance = (
        held_inputs(
            args.review,
            args.review_hash,
            args.config_hash,
            args.expectations_hash,
            families,
            backend,
        )
        if args.review
        else (None, None, "AI-assisted development fixture")
    )
    if args.print_config:
        print(config_identity(backend))
        return
    if args.review:
        # Exclusive receipt creation precedes scoring. One reviewed holdout
        # cannot silently become a tuning loop in this disposable checkout.
        locks = Path(".cache/c3/heldout-locks").resolve()
        locks.mkdir(parents=True, exist_ok=True)
        receipt = locks / f"c3-heldout-{args.review_hash}.started"
        with receipt.open("x", encoding="ascii") as handle:
            handle.write(
                json.dumps(
                    {
                        "configuration": args.config_hash,
                        "judgments": args.review_hash,
                        "expectations": args.expectations_hash,
                    }
                )
                + "\n"
            )
    args.output.mkdir(parents=True, exist_ok=False)
    results = evaluate(families, judged, args.output, backend, expectations)
    (args.output / "result.json").write_text(
        json.dumps(
            {
                "partition": partition,
                "configuration": config_identity(backend),
                "judgment_provenance": provenance,
                "judgment_review": "owner-approved, AI-assisted"
                if judged
                else "development fixture",
                "judgment_sha256": args.review_hash,
                "expectations_sha256": args.expectations_hash,
                "no_role_set_loss_in_packing": all(
                    not query[mode]["roles"].get("at_10") or query[mode]["complete_packed"]
                    for query in results
                    for mode in ("orchestrated", "orchestrated_dense")
                ),
                "queries": results,
                "summary": {
                    mode: summarize(results, mode)
                    for mode in ("literal", "dense", "orchestrated", "orchestrated_dense")
                },
            },
            indent=2,
        )
        + "\n"
    )


def parse():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--review-hash")
    parser.add_argument("--config-hash")
    parser.add_argument("--expectations-hash")
    parser.add_argument("--print-config", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    execute(parse(), Synthetic())
