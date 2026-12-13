"""Summarize the locked case receipts without changing any ranking or decision."""

import math
from collections import Counter
from statistics import mean


def _sample(cases, measure):
    values = [(case["id"], value) for case in cases if (value := measure(case)) is not None]
    return {
        "eligible": [ident for ident, _ in values],
        "count": len(values),
        "mean": mean(value for _, value in values) if values else None,
        "failures": [ident for ident, value in values if value is False],
    }


def _verdict(result):
    status = result["status"]
    return {"passed": True, "failed": False}.get(status)


def _timings(cases, key):
    values = [
        (case["id"], value) for case in cases if (value := case["timings_ms"].get(key)) is not None
    ]
    samples = sorted(value for _, value in values)
    return {
        "eligible": [ident for ident, _ in values],
        "count": len(samples),
        "p95_ms": samples[math.ceil(0.95 * len(samples)) - 1] if samples else None,
    }


def summarize(queries, mode):
    cases = [dict(q[mode], id=q["id"], expected=q["expected"]) for q in queries]
    return {
        "packet_decisions": {
            expected: _sample(
                [c for c in cases if c["expected"] == expected], lambda c: c["correct"]
            )
            for expected in ("supported", "clarify", "abstain")
        },
        "ranked_discovery": {
            "status": dict(Counter(c["ranking"]["status"] for c in cases)),
            "excluded": {
                c["id"]: c["ranking"] for c in cases if c["ranking"]["status"] != "measured"
            },
            **{
                f"{metric}_at_{k}": _sample(cases, lambda c: c["ranking"].get(f"{metric}_at_{k}"))
                for k in (3, 10)
                for metric in ("recall", "ndcg")
            },
        },
        "required_citations_coverage": _sample(
            cases, lambda c: c["required_citations"].get("coverage")
        ),
        "authority_coverage": _sample(cases, lambda c: c["authority"].get("coverage")),
        "ambiguity_coverage": _sample(cases, lambda c: c["ambiguity"].get("coverage")),
        "correct_non_selection": _sample(cases, lambda c: c["ambiguity"].get("non_selection")),
        "display_coverage": _sample(cases, lambda c: c["display"].get("coverage")),
        "display_without_selection": _sample(cases, lambda c: c["display"].get("non_selection")),
        "independent_roles": {
            f"at_{k}": _sample(cases, lambda c: c["roles"].get(f"at_{k}")) for k in (3, 5, 10)
        },
        "complete_packed": _sample(cases, lambda c: c["complete_packed"]),
        "claims": {
            kind: {
                **_sample(cases, lambda c: _verdict(c[kind])),
                "unmeasured": [c["id"] for c in cases if c[kind]["status"] == "unmeasured"],
            }
            for kind in ("refusal", "explanation", "reasons")
        },
        "partial_support": _sample(
            cases,
            lambda c: c["partial_support"]["correct"] if c["partial_support"] else None,
        ),
        "citation_validity_and_authorization": _sample(cases, lambda c: _verdict(c["citations"])),
        "citations_checked": sum(c["citations"]["count"] for c in cases),
        "context_budget": _sample(cases, lambda c: c["context_budget"]["compliant"]),
        "mandatory_retention": _sample(cases, lambda c: c["mandatory_retention"]),
        "context_tokens": {
            field: {
                key: _sample(cases, lambda c: c[field][key] if c[field]["tokens"] else None)
                for key in ("irrelevant_share", "redundant_share")
            }
            for field in ("uncompressed_fields", "packed_fields")
        },
        "timings": {
            key: _timings(cases, key)
            for key in ("retrieve", "discovery", "structured", "orchestration", "packing")
        },
    }
