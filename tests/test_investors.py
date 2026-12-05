"""Offline: rubrics are valid, RAG returns profile text, canned answers stay on topic."""
import pytest
from pydantic import ValidationError

from pitchence.demo import TRL_ANSWER, answer_for
from pitchence.investors import INVESTOR_IDS, Rubric, load_investor
from pitchence.rag import retrieve


@pytest.mark.parametrize("inv_id", INVESTOR_IDS)
def test_rubric_weights_sum_to_100(inv_id):
    inv = load_investor(inv_id)
    assert sum(c.weight for c in inv.rubric.criteria) == 100
    assert len(inv.sections()) >= 5


def test_bad_rubric_rejected():
    with pytest.raises(ValidationError):
        Rubric(investor_id="x", name="x", criteria=[
            {"id": "a", "name": "a", "weight": 60, "green": "g", "red": "r"},
            {"id": "b", "name": "b", "weight": 30, "green": "g", "red": "r"}])


def test_retrieve_returns_investor_text():
    docs = retrieve("eu_climate_fund", "overstated TRL with no field data", k=2)
    assert len(docs) == 2 and any("TRL" in d for d in docs)


def test_canned_answers_follow_topic_and_do_not_repeat():
    assert answer_for("v1", "trl_mismatch", []) == TRL_ANSWER["v1"]
    first = answer_for("v2", "commercial", [])
    assert answer_for("v2", "commercial", [first]) != first
    assert answer_for("v2", None, []) == answer_for("v2", "other", [])
