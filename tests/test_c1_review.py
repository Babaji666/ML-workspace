import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path("scripts/c1/blind_review.py")
SPEC = importlib.util.spec_from_file_location("c1_blind_review", SCRIPT)
review = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review)


@pytest.fixture
def freeze(tmp_path, monkeypatch):
    corpus = tmp_path / "corpus.json"
    corpus.write_text(
        json.dumps(
            {
                "queries": [{"id": "Q", "split": "held_out", "slice": "ambiguous"}],
                "records": [{"id": name, "split": "held_out"} for name in ("A", "B")],
            }
        )
    )
    monkeypatch.setattr(review, "SOURCE", corpus)
    source = tmp_path / "submitted.json"
    target = tmp_path / "locked.json"

    def apply(question):
        source.write_text(
            json.dumps(
                {
                    "corpus_sha256": review.digest(corpus),
                    "reviewer": "fixture",
                    "judgments": [question],
                }
            )
        )
        review.freeze(source, target)
        return json.loads(target.read_text())["judgments"][0]

    return apply


@pytest.mark.parametrize("outcome", ["ambiguous", "insufficient_evidence"])
def test_positive_relevance_has_no_answer_authority(freeze, outcome):
    record = {"id": "Q", "outcome": outcome, "grades": {"A": 2, "B": 1}, "roles": {}}
    assert freeze(record) == record


def test_reject_invalid_evidence_even_when_abstaining(freeze):
    with pytest.raises(ValueError, match="Invalid grades"):
        freeze({"id": "Q", "outcome": "ambiguous", "grades": {"foreign": 1}, "roles": {}})


def test_reject_unsupported_assertion_in_abstention(freeze):
    with pytest.raises(ValueError, match="Factual assertions"):
        freeze(
            {
                "id": "Q",
                "outcome": "insufficient_evidence",
                "grades": {"A": 1},
                "roles": {},
                "assertions": ["unsupported result"],
            }
        )


@pytest.mark.parametrize(
    "selected, asserted, ids, scope",
    [
        ("B", [], ["A", "B"], ["A"]),
        (None, ["unsupported result"], ["A"], ["A"]),
        (None, [], ["foreign"], ["A"]),
    ],
)
def test_response_cannot_substitute_assert_or_exceed_scope(selected, asserted, ids, scope):
    with pytest.raises(ValueError):
        review.validate_evidence_response("clarify", ids, scope, selected, asserted)
