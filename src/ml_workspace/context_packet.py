"""Deterministic extractive packing. This module never invokes a model."""

import json
from dataclasses import dataclass
from typing import Callable

from ml_workspace.intelligence import Evidence
from ml_workspace.retrieval import Decision, Packet


@dataclass(frozen=True)
class PackedContext:
    text: str
    tokens: int
    reserved: int
    packet_decision: Decision
    decision: Decision
    reason: str | None
    citations: tuple[str, ...]
    mandatory: tuple[str, ...]
    skipped: tuple[str, ...]


def _spans(evidence: Evidence):
    # Whole evidence fields preserve units, negation and precision. Offsets
    # are Unicode code-point indices in the reopened original fields.
    selected = []
    seen = set()
    for field in ("title", "detail"):
        text = getattr(evidence, field)
        if text and text not in seen:
            selected.append({"field": field, "start": 0, "end": len(text), "text": text})
            seen.add(text)
    return {
        "kind": evidence.kind,
        "source": evidence.id,
        "revision": evidence.revision,
        "citation": evidence.citation,
        "spans": selected,
    }


def _diverse(evidence, used):
    recent = set(used)
    novel, repeated = [], []
    for e in evidence:
        identity = (e.workspace, e.id)
        if identity in recent:
            repeated.append(e)
        else:
            novel.append(e)
            recent.add(identity)
    return (*novel, *repeated)


def pack_context(
    packet: Packet,
    count: Callable[[str], int],
    *,
    allowance: int,
    reserved: int,
    instructions: str,
) -> PackedContext:
    """Count the exact rendered candidate and reserve output separately."""
    if not 0 < allowance <= 32768 or not 0 <= reserved < allowance:
        raise ValueError("Invalid context or output allowance.")
    if len(instructions.encode("utf-8")) > 8192:
        raise ValueError("Oversized context instructions.")
    budget = allowance - reserved
    required = {c for claim in packet.claims for c in claim.citations}
    required.update(c for _, c in packet.requirements.satisfied)
    required.update(e.citation for e in (*packet.resolved, *packet.ambiguity))
    by_citation = {
        e.citation: e
        for e in (*packet.authority, *packet.resolved, *packet.ambiguity, *packet.support)
    }
    for edge in packet.relationships:
        if edge.target in required:
            required.update((edge.source, edge.provenance))
    if not required <= by_citation.keys():
        raise ValueError("Mandatory evidence is missing from the full packet.")
    mandatory = tuple(c for c in by_citation if c in required)
    optional = _diverse(
        (e for c, e in by_citation.items() if c not in required),
        ((by_citation[c].workspace, by_citation[c].id) for c in mandatory),
    )
    claims = [
        {
            "subject": c.subject,
            "value": c.value,
            "citations": c.citations,
            "decision": c.decision,
            "restrictions": c.restrictions,
            **({"category": c.category, "reason_code": c.reason_code} if c.category else {}),
        }
        for c in packet.claims
    ]
    meta = {
        "version": packet.version,
        "intent": packet.intent,
        "decision": packet.decision,
        "reasons": packet.reasons,
        "scope": packet.scope,
        "claims": claims,
        "roles": packet.requirements.satisfied,
        "missing_roles": packet.requirements.missing,
        "resolved": [e.citation for e in packet.resolved],
        "ambiguity": [e.citation for e in packet.ambiguity],
    }

    def render(selected):
        links = [
            {
                "source": link.source,
                "target": link.target,
                "meaning": link.meaning,
                "validator": link.validator,
                "provenance": link.provenance,
            }
            for link in packet.relationships
            if {link.source, link.target, link.provenance} <= selected.keys()
        ]
        text = (
            instructions
            + "\n\n"
            + json.dumps(
                {
                    "context": meta,
                    "relationships": links,
                    "untrusted_excerpts": list(selected.values()),
                },
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
        )
        tokens = count(text)
        if type(tokens) is not int or tokens < 0:
            raise ValueError("Invalid rendered token count.")
        return text, tokens

    selected = {c: _spans(by_citation[c]) for c in mandatory}
    text, tokens = render(selected)
    if tokens > budget:
        return PackedContext(
            "",
            0,
            reserved,
            packet.decision,
            "abstain",
            "context-budget",
            (),
            mandatory,
            tuple(by_citation),
        )
    skipped = []
    for e in optional:
        selected[e.citation] = _spans(e)
        attempt, cost = render(selected)
        if cost <= budget:
            text, tokens = attempt, cost
        else:
            del selected[e.citation]
            skipped.append(e.citation)
    return PackedContext(
        text,
        tokens,
        reserved,
        packet.decision,
        packet.decision,
        None,
        tuple(selected),
        mandatory,
        tuple(skipped),
    )
