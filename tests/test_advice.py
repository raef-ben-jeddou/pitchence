from pitchence.advice import ADVICE, advice_for
from pitchence.models import FlawId


def test_every_flaw_type_has_advice():
    assert set(ADVICE) == set(FlawId)
    for a in ADVICE.values():
        assert a.do and a.rule


def test_advice_accepts_the_string_id():
    assert advice_for("revenue_mismatch") is ADVICE[FlawId.REVENUE_MISMATCH]
