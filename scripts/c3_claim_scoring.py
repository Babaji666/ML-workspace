"""Qualification-only scoring of independent C3 evidence and claim lanes."""

import math
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ml_workspace.vector_relationships import complete_roles


class ClaimExpectation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    refusal: (
        Literal["numeric", "damage", "failure", "single-score", "equivalence", "inference"] | None
    ) = None
    reasons: tuple[str, ...] = ()
    authority: tuple[str, ...] = ()
    ambiguity: tuple[str, ...] = ()
    display: tuple[str, ...] = ()
    required_records: tuple[str, ...] = ()
    explanation: tuple[tuple[str, ...], ...] = ()


def ranking_scores(route, grades, requested, attempted, reasons):
    if not requested or (
        not attempted
        and any(reason in ("entity-ambiguous", "entity-missing") for reason in reasons)
    ):
        return {"status": "not_applicable"}
    if not attempted or route is None or route.state not in ("matches", "no-match"):
        return {"status": "unmeasured", "outcome": route.state if route else "missing"}
    relevant = sorted((v for v in grades.values() if v), reverse=True)
    order = list(dict.fromkeys(e.id for e in route.items))
    result = {"status": "measured", "ranked": order, "relevant_sources": len(relevant)}
    if not relevant:
        return {**result, "status": "not_applicable", "outcome": "no-positive-judgments"}
    gains = [grades.get(ident, 0) for ident in order]
    for k in (3, 10):
        result[f"recall_at_{k}"] = sum(v > 0 for v in gains[:k]) / len(relevant)
        result[f"ndcg_at_{k}"] = sum(
            (2**v - 1) / math.log2(i + 2) for i, v in enumerate(gains[:k])
        ) / sum((2**v - 1) / math.log2(i + 2) for i, v in enumerate(relevant[:k]))
    return result


def coverage(items, expected):
    actual = {item.id for item in items}
    if not expected:
        return {"status": "not_applicable", "actual": sorted(actual)}
    missing = sorted(set(expected) - actual)
    return {
        "status": "measured",
        "actual": sorted(actual),
        "missing": missing,
        "expected": list(expected),
        "coverage": 1 - len(missing) / len(expected),
    }


def independent_roles(items, roles):
    return complete_roles(
        items,
        {role: {e.citation for e in items if e.id in sources} for role, sources in roles.items()},
    )


def citation_audit(packet, reopen, authorize):
    evidence = {
        e.citation: e
        for e in (
            *packet.resolved,
            *packet.ambiguity,
            *packet.authority,
            *packet.support,
            *(e for route in packet.routes for e in route.items),
        )
    }
    unauthorized = sorted(
        c for c, e in evidence.items() if e.workspace != packet.workspace or not authorize(e)
    )
    stale = sorted(c for c, e in evidence.items() if c not in unauthorized and reopen(e) != e)
    references = {c for claim in packet.claims for c in claim.citations}
    references.update(
        c
        for link in getattr(packet, "relationships", ())
        for c in (link.source, link.target, link.provenance)
    )
    requirements = getattr(packet, "requirements", None)
    if requirements:
        references.update(c for _, c in requirements.satisfied)
    dangling = sorted(references - evidence.keys())
    return {
        "status": "failed"
        if unauthorized or stale or dangling
        else "passed"
        if evidence
        else "not_applicable",
        "count": len(evidence),
        "unauthorized": unauthorized,
        "stale": stale,
        "dangling": dangling,
    }


def claim_outcomes(packet, expectation, structured, citations_ok):
    if expectation.refusal:
        # Fixture output has a single factual lane. A supported claim in
        # that lane asserts the forbidden fact; discovery text is separate.
        asserted = any(c.decision == "supported" for c in packet.claims)
        numeric = expectation.refusal == "numeric" and any(
            re.search(r"(?<!\w)[−+-]?\d+(?:\.\d+)?%?(?!\w)", c.value) for c in packet.claims
        )
        permitted = (
            "incompatible" if expectation.refusal in ("equivalence", "single-score") else "no-match"
        )
        state = structured.state if structured else None
        status = (
            "failed"
            if asserted or numeric or state == "answered"
            else "passed"
            if state == permitted and citations_ok
            else "unmeasured"
        )
        refusal = {"status": status, "subject": expectation.refusal, "factual_state": state}
    else:
        refusal = {"status": "not_applicable"}

    if not expectation.explanation:
        return refusal, {"status": "not_applicable"}
    authority_citations = {e.id: e.citation for e in packet.authority}
    citations = {authority_citations[k] for k in expectation.authority if k in authority_citations}
    matching = [
        claim
        for claim in packet.claims
        if claim.value
        and citations
        and citations <= set(claim.citations)
        and len(citations) == len(expectation.authority)
        and all(
            any(term.casefold() in claim.value.casefold() for term in group)
            for group in expectation.explanation
        )
    ]
    # An admitted explanation still cannot earn credit when it endorses
    # the prohibited inference, or when its citations fail verification.
    status = "passed" if matching and refusal["status"] == "passed" and citations_ok else "failed"
    return refusal, {"status": status, "emitted": [c.value for c in packet.claims if c.value]}


def evaluate_lanes(
    packet, expectation, grades, roles, *, ranked_requested, discovery_attempted, reopen, authorize
):
    ranked = next((r for r in packet.routes if r.channel in ("lexical", "semantic")), None)
    structured = next((r for r in packet.routes if r.channel == "structured"), None)
    citations = citation_audit(packet, reopen, authorize)
    refusal, explanation = claim_outcomes(
        packet, expectation, structured, citations["status"] != "failed"
    )
    ambiguity = coverage(packet.ambiguity, expectation.ambiguity)
    if expectation.ambiguity:
        ambiguity["non_selection"] = not packet.resolved and packet.decision == "clarify"
    display = coverage(packet.support, expectation.display)
    if expectation.display:
        display["non_selection"] = not packet.resolved
    relevant = (*packet.authority, *packet.support, *packet.ambiguity, *packet.resolved)
    partial = None
    if expectation.refusal:
        context = any(grades.get(e.id, 0) > 0 for e in (*packet.authority, *packet.support))
        roles_complete = independent_roles(packet.support, roles) if roles else None
        supported_explanation = (
            explanation["status"] == "passed" if expectation.explanation else None
        )
        support = (
            supported_explanation
            if expectation.explanation
            else (roles_complete if roles else context if ranked_requested else None)
        )
        partial = {
            "relevant_context": context,
            "roles_complete": roles_complete,
            "supported_explanation": supported_explanation,
            "unsupported_fact_refused": refusal["status"] == "passed",
            "correct": support and refusal["status"] == "passed" if support is not None else None,
        }
    return {
        "ranking": ranking_scores(
            ranked, grades, ranked_requested, discovery_attempted, packet.reasons
        ),
        "authority": coverage(packet.authority, expectation.authority),
        "ambiguity": ambiguity,
        "display": display,
        "required_citations": coverage(relevant, expectation.required_records),
        "roles": {f"at_{k}": independent_roles(packet.support[:k], roles) for k in (3, 5, 10)}
        if roles
        else {},
        "refusal": refusal,
        "explanation": explanation,
        "partial_support": partial,
        "reasons": {
            "expected": list(expectation.reasons),
            "actual": list(packet.reasons),
            "status": ("passed" if set(expectation.reasons) <= set(packet.reasons) else "failed")
            if expectation.reasons
            else "not_applicable",
        },
        "citations": citations,
    }
