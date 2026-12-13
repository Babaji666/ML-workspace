import json
from pathlib import Path

from ml_workspace.intelligence import cite
from ml_workspace.vector_relationships import Edge, complete_roles, expand


def ref(name, kind="run"):
    return cite("test", kind, name, name, "evidence", "field", "#/", name)


def test_relationship_fixture_filters_and_limits():
    fixtures = json.loads(Path("docs/c1/c2-relationship-fixtures.json").read_text())
    for case in fixtures:
        a, b, c = map(ref, case["refs"])
        edges = [
            Edge(a, c, "membership"),
            Edge(a, b, "evaluation"),
            Edge(b, a, "evaluation"),
            Edge(a, b, "evaluation"),
        ]

        def resolve(x):
            return (e for e in edges if e.source == x)

        expanded = expand(
            [a],
            resolve,
            lambda x: x.id != c.id,
            lambda e: case["role"] if e.kind == "evaluation" else None,
        )
        assert [h.evidence for h in expanded] == [a, b]
        assert complete_roles([a, b], {"result": {a.citation}, case["role"]: {b.citation}})
        assert not complete_roles([a, b], {"result": {a.citation}, case["role"]: {a.citation}})


def test_bounded_validated_expansion():
    roots = [ref(str(i)) for i in range(7)]
    forbidden = ref("private")

    def links(x):
        assert x in roots[:5]
        return [Edge(x, forbidden, "evaluation")] + [
            Edge(x, ref(x.id + "-" + str(i)), "evaluation") for i in range(6)
        ]

    result = expand(roots, links, lambda x: x != forbidden, lambda _: "verified")
    assert len(result) == 20
    assert all(h.evidence != forbidden for h in result)
    assert len({h.evidence.citation for h in result}) == 20
