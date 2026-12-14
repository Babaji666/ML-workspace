"""Internal, read-only retrieval orchestration with revision-bound evidence."""

import sqlite3
from dataclasses import dataclass, replace
from itertools import islice
from time import monotonic
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ml_workspace.intelligence import Answer, Evidence, Id, Kind, Query, fingerprint
from ml_workspace.vector_relationships import Edge, complete_roles, expand

Mode = Literal["auto", "structured", "lexical", "semantic"]
Decision = Literal["supported", "clarify", "abstain"]
State = Literal[
    "answered",
    "matches",
    "no-match",
    "unsupported",
    "unavailable",
    "busy",
    "stale",
    "timeout",
    "ambiguous",
    "incompatible",
    "conflict",
]


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["dataset", "experiment", "run", "model"]
    exact_id: Id | None = None
    name: str | None = Field(None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def single_selector(self):
        if (self.exact_id is None) == (self.name is None):
            raise ValueError("Choose exactly one entity selector.")
        return self


class EvidenceRole(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(min_length=1, max_length=80)
    citations: tuple[str, ...] = Field(min_length=1, max_length=20)
    relationship: str | None = Field(None, max_length=80)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    mode: Mode = "auto"
    fact: str | None = Field(None, min_length=1, max_length=512)
    discovery: str | None = Field(None, min_length=1, max_length=512)
    entity: Entity | None = None
    kind: Kind = "all"
    dataset: Id | None = None
    experiment: Id | None = None
    status: Literal["COMPLETED", "FAILED", "RUNNING"] | None = None
    runs: tuple[Id, ...] = Field(default=(), max_length=2)
    roles: tuple[EvidenceRole, ...] = Field(default=(), max_length=8)
    limit: int = Field(default=20, ge=1, le=20)

    @model_validator(mode="after")
    def validate_intent(self):
        if not (self.fact or self.discovery):
            raise ValueError("Request a fact or a discovery search.")
        if self.mode == "structured" and (not self.fact or self.discovery):
            raise ValueError("Structured mode requires a factual request.")
        if self.mode in {"lexical", "semantic"} and not self.discovery:
            raise ValueError("Discovery mode requires search text.")
        if len({role.name for role in self.roles}) != len(self.roles):
            raise ValueError("Duplicate evidence roles.")
        return self


@dataclass(frozen=True)
class Resolved:
    state: Literal["resolved", "missing", "ambiguous"]
    choices: tuple[Evidence, ...] = ()
    more: bool = False


@dataclass(frozen=True)
class Route:
    state: State
    items: tuple[Evidence, ...] = ()
    channel: str = ""
    more: bool = False


@dataclass(frozen=True)
class Claim:
    subject: str
    value: str
    decision: Decision
    citations: tuple[str, ...]
    restrictions: tuple[str, ...] = ()
    category: Literal["observation", "negative-explanation", "refusal"] | None = None
    reason_code: str | None = None


@dataclass(frozen=True)
class VerifiedLink:
    source: str
    target: str
    meaning: str
    validator: str
    provenance: str


@dataclass(frozen=True)
class Requirements:
    required: tuple[str, ...] = ()
    satisfied: tuple[tuple[str, str], ...] = ()
    missing: tuple[str, ...] = ()


@dataclass(frozen=True)
class Packet:
    version: int
    workspace: str
    revision: str
    intent: str
    requested_mode: Mode
    scope: tuple[tuple[str, str], ...]
    resolved: tuple[Evidence, ...]
    ambiguity: tuple[Evidence, ...]
    routes: tuple[Route, ...]
    claims: tuple[Claim, ...]
    authority: tuple[Evidence, ...]
    support: tuple[Evidence, ...]
    relationships: tuple[VerifiedLink, ...]
    requirements: Requirements
    decision: Decision
    reasons: tuple[str, ...]

    @property
    def identity(self):
        return fingerprint(
            [
                self.version,
                self.workspace,
                self.revision,
                self.intent,
                self.requested_mode,
                self.scope,
                [e.citation for e in self.resolved],
                [e.citation for e in self.ambiguity],
                [(r.channel, r.state, r.more, [e.citation for e in r.items]) for r in self.routes],
                [
                    (c.subject, c.value, c.citations, c.decision, c.restrictions)
                    + ((c.category, c.reason_code) if c.category else ())
                    for c in self.claims
                ],
                [
                    (r.source, r.target, r.meaning, r.validator, r.provenance)
                    for r in self.relationships
                ],
                self.requirements.satisfied,
                self.requirements.missing,
                self.decision,
                self.reasons,
            ]
        )


class Authority(Protocol):
    workspace: str

    def revision(self) -> str: ...
    def resolve(self, entity: Entity, query: Query) -> Resolved: ...
    def eligible(self, evidence: Evidence, query: Query, identities: tuple) -> bool: ...
    def reopen(self, evidence: Evidence) -> Evidence | None: ...
    def structured(self, query: Query, stop) -> Answer: ...
    def discover(self, mode: str, query: Query, identities: tuple, stop) -> Route: ...


class _Reject(Exception):
    def __init__(self, state):
        self.state = state


class SourceChanged(ValueError):
    """A backend's authoritative revision is no longer usable."""


def _roles(roles, records, links):
    # A role requiring independent support is assigned to the underlying
    # source, even when two evidence fields or revisions cite that source.
    by_citation = {e.citation: (e.workspace, e.kind, e.id) for e in records}
    representatives = {}
    for citation, identity in by_citation.items():
        representatives.setdefault(identity, citation)
    canonical = tuple(e for e in records if representatives[by_citation[e.citation]] == e.citation)
    available = {
        role.name: tuple(
            c
            for c in role.citations
            if c in by_citation
            and (
                not role.relationship
                or any(link.target == c and link.meaning == role.relationship for link in links)
            )
        )
        for role in roles
    }
    eligible = {
        name: {representatives[by_citation[c]] for c in citations}
        for name, citations in available.items()
    }
    selected = {}
    missing = []
    for name, options in eligible.items():
        augmented = {**selected, name: options}
        if complete_roles(canonical, augmented):
            selected = augmented
        else:
            missing.append(name)
    assignments = []
    used = set()
    for name, options in selected.items():
        remaining = {
            k: v for k, v in selected.items() if k not in {name, *(n for n, _ in assignments)}
        }
        for choice in sorted(options - used):
            if complete_roles(canonical, {k: v - used - {choice} for k, v in remaining.items()}):
                actual = next(c for c in available[name] if by_citation[c] == by_citation[choice])
                assignments.append((name, actual))
                used.add(choice)
                break
    return Requirements(tuple(eligible), tuple(assignments), tuple(missing))


def _query(request, text, *, factual=False):
    return Query(
        q=text,
        kind=request.kind,
        dataset=request.dataset,
        experiment=request.experiment,
        status=request.status,
        runs=list(request.runs) if factual else [],
        limit=request.limit,
        offset=getattr(request, "offset", 0),
    )


def retrieve(
    request: Request,
    source: Authority,
    *,
    timeout=5,
    clock=monotonic,
    relationships=None,
    verify_relationship=None,
) -> Packet:
    """Assemble one packet. Backend hints never confer authority or permission."""
    if not 0 < timeout <= 5:
        raise ValueError("Deadline must be in (0, 5] seconds.")
    deadline = clock() + timeout
    intent = (
        "compound"
        if request.fact and request.discovery
        else "fact"
        if request.fact
        else "discovery"
    )
    scope = tuple(
        (field, value)
        for field in ("kind", "dataset", "experiment", "status")
        if (value := getattr(request, field)) not in ("all", None)
    )
    revision = ""
    routes = []
    opened = {}
    identities = ()
    choices = ()
    claims = ()
    facts = ()
    support = ()
    links = ()
    requirements = Requirements(
        tuple(r.name for r in request.roles), (), tuple(r.name for r in request.roles)
    )

    def stop():
        return clock() >= deadline

    def check(*, fresh=False):
        if stop():
            raise _Reject("timeout")
        if fresh and source.revision() != revision:
            raise _Reject("stale")

    def eligible(evidence, query, restricted=()):
        return evidence.workspace == source.workspace and source.eligible(
            evidence, query, restricted
        )

    def validated(items, query, restricted=()):
        valid = {}
        for e in islice(items, 20):
            check()
            if not eligible(e, query, restricted):
                continue
            if e.citation not in opened:
                opened[e.citation] = source.reopen(e)
            current = opened[e.citation]
            if current != e or any(
                (old.kind, old.id) == (e.kind, e.id)
                and old.revision != e.revision
                and old.field == e.field
                for old in opened.values()
                if old is not None
            ):
                raise _Reject("stale")
            valid[e.citation] = current
        return tuple(valid.values())

    def packet(decision, reasons, *, ambiguous=()):
        return Packet(
            1,
            source.workspace,
            revision,
            intent,
            request.mode,
            scope,
            choices,
            ambiguous,
            tuple(routes),
            claims,
            facts,
            support,
            links,
            requirements,
            decision,
            tuple(reasons),
        )

    discovery_query = _query(request, request.discovery or request.fact)
    fact_query = _query(request, request.fact or request.discovery, factual=True)
    try:
        begin = getattr(source, "begin_request", None)
        if begin:
            begin(stop)
        revision = source.revision()
        check()
        if request.entity:
            resolved = source.resolve(request.entity, discovery_query)
            current = validated(resolved.choices, discovery_query)
            if any(not eligible(e, discovery_query) for e in current):
                raise _Reject("stale")
            check(fresh=True)
            if resolved.state == "ambiguous":
                routes.append(Route("ambiguous", more=resolved.more))
                return packet("clarify", ["entity-ambiguous"], ambiguous=current)
            if (
                resolved.state != "resolved"
                or len(current) != 1
                or current[0].kind != request.entity.kind
                or request.entity.exact_id
                and current[0].id != request.entity.exact_id
            ):
                return packet("abstain", ["entity-missing"])
            choices = current
            entity = current[0]
            identities = ((entity.kind, entity.id),)
            if request.fact:
                if entity.kind == "dataset":
                    fact_query = fact_query.model_copy(update={"dataset": entity.id})
                elif entity.kind == "experiment":
                    fact_query = fact_query.model_copy(update={"experiment": entity.id})
                elif not fact_query.runs or entity.id not in fact_query.runs:
                    return packet("abstain", ["explicit-entity-not-bound-to-fact"])
        if request.fact:
            answer = source.structured(fact_query, stop)
            check()
            facts = validated(answer.items, fact_query)
            state = (
                ("answered" if len(facts) == len(answer.items) and facts else "unavailable")
                if answer.state == "answered"
                else ("no-match" if answer.state == "insufficient_evidence" else answer.state)
            )
            decision = (
                "supported"
                if state == "answered"
                else "clarify"
                if state == "ambiguous"
                else "abstain"
            )
            restrictions = ()
            if state == "incompatible":
                restrictions = ("comparison-ineligible",)
            elif any(e.kind == "pair" or e.kind.startswith("validation_") for e in facts):
                restrictions = ("validation-scope-only",)
            claim_text = (
                answer.message
                if decision == "supported"
                or (state == "incompatible" and facts and len(facts) == len(answer.items))
                else ""
            )
            findings = getattr(answer, "claims", ())
            trusted = {item.citation for item in facts}
            if findings:
                if any(not c.citations or not set(c.citations) <= trusted for c in findings):
                    raise _Reject("stale")
                claims = findings
            elif facts:
                claims = (
                    Claim(
                        "structured",
                        claim_text,
                        decision,
                        tuple(e.citation for e in facts),
                        restrictions,
                    ),
                )
            routes.append(Route(state, facts, "structured", answer.more))
        if request.discovery:
            channel = "semantic" if request.mode == "semantic" else "lexical"
            result = source.discover(channel, discovery_query, identities, stop)
            check()
            if result.state in {"matches", "conflict"}:
                support = validated(result.items, discovery_query, identities)
            state = result.state if result.state != "matches" or support else "no-match"
            routes.append(Route(state, support, channel, result.more))
            if state == "matches" and relationships and verify_relationship:

                def authorize(e):
                    return eligible(e, discovery_query, identities)

                verified = {}

                def verify(edge: Edge):
                    receipt = verify_relationship(edge)
                    if (
                        receipt
                        and receipt.source == edge.source.citation
                        and receipt.target == edge.target.citation
                        and receipt.provenance in opened
                        and opened[receipt.provenance] is not None
                    ):
                        verified[receipt.target] = receipt
                        return receipt.meaning
                    return None

                expanded = expand(support, relationships, authorize, verify)
                neighbors = validated(
                    (hit.evidence for hit in expanded if hit.source), discovery_query, identities
                )
                neighbors = neighbors[: max(0, 20 - len(support))]
                support += neighbors
                links = tuple(verified[e.citation] for e in neighbors)
        records = tuple({e.citation: e for e in (*facts, *support)}.values())
        if request.roles:
            requirements = _roles(request.roles, records, links)
        for items, query, scope_ids in (
            (choices, discovery_query, ()),
            (facts, fact_query, ()),
            (support, discovery_query, identities),
        ):
            if any(not eligible(e, query, scope_ids) for e in items):
                raise _Reject("stale")
        check(fresh=True)
        states = tuple(r.state for r in routes if r.state not in {"answered", "matches"})
        reasons = (*states, *(("missing-evidence-roles",) if requirements.missing else ()))
        return packet(
            "clarify" if "ambiguous" in states else "abstain" if reasons else "supported", reasons
        )
    except (TimeoutError, _Reject, SourceChanged, sqlite3.Error, OSError) as exc:
        if isinstance(exc, _Reject):
            state = exc.state
        elif isinstance(exc, TimeoutError) or stop():
            state = "timeout"
        else:
            state = "stale" if isinstance(exc, SourceChanged) else "unavailable"
        return replace(
            packet("abstain", [state]),
            revision=revision,
            resolved=(),
            routes=(Route(state),),
            claims=(),
            authority=(),
            support=(),
            relationships=(),
            requirements=Requirements(requirements.required, (), requirements.required),
        )
