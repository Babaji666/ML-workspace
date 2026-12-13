"""Bounded one-hop expansion using authoritative relationship validators."""

from dataclasses import dataclass
from itertools import islice

from ml_workspace.intelligence import Evidence


@dataclass(frozen=True)
class Edge:
    source: Evidence
    target: Evidence
    kind: str


@dataclass(frozen=True)
class Candidate:
    evidence: Evidence
    source: str | None = None
    relationship: str | None = None


def expand(roots, resolve, authorize, verify):
    """Return five ranked parents and up to three verified neighbors each.

    Resolve, authorize and verify belong to the evidence authority. Verify
    returns the supported relationship label, or None. It must distinguish
    navigational membership from a relationship supporting a scientific claim.
    """
    selected = {}
    for parent in islice(roots, 50):
        if authorize(parent):
            selected.setdefault(parent.citation, Candidate(parent))
        if len(selected) == 5:
            break
    for root in tuple(selected.values()):
        parent = root.evidence
        added = 0
        for edge in islice(resolve(parent), 16):
            target = edge.target
            if (
                edge.source != parent
                or target.workspace != parent.workspace
                or target.citation in selected
                or not authorize(target)
            ):
                continue
            relationship = verify(edge)
            if relationship is None:
                continue
            selected[target.citation] = Candidate(target, parent.citation, relationship)
            added += 1
            if added == 3:
                break
    if any(not authorize(item.evidence) for item in selected.values()):
        raise ValueError("Expanded evidence changed or failed authorization.")
    return list(selected.values())


def complete_roles(evidence, roles):
    """Require a distinct source for every independently required role."""
    available = {item.citation for item in islice(evidence, 20)}
    eligible = [available.intersection(citations) for citations in roles.values()]
    assignments = {}

    def assign(role, seen):
        for citation in sorted(eligible[role] - seen):
            seen.add(citation)
            if citation not in assignments or assign(assignments[citation], seen):
                assignments[citation] = role
                return True
        return False

    return len(eligible) <= len(available) and all(
        assign(role, set()) for role in range(len(eligible))
    )
