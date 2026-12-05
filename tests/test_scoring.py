"""Offline: the Python scoring and verdict contract."""
import pytest

from pitchence.investors import load_investor
from pitchence.scoring import compute_score, criterion_points, verdict

EU = load_investor("eu_climate_fund").rubric  # weights 25,15,15,15,15,10,5
IDS = [c.id for c in EU.criteria]


def all_(status):
    return {i: status for i in IDS}


def test_all_green_is_100_invest():
    s = all_("green")
    assert compute_score(EU, s) == 100
    assert verdict(100, EU, s) == "Invest"


def test_all_red_is_0_pass():
    s = all_("red")
    assert compute_score(EU, s) == 0
    assert verdict(0, EU, s) == "Pass"


def test_all_amber_is_50_hold():
    s = all_("amber")
    assert compute_score(EU, s) == 50
    assert verdict(50, EU, s) == "Hold"


def test_amber_is_half_weight():
    s = all_("green") | {"trl_evidence": "amber"}
    assert criterion_points(EU, s)["trl_evidence"] == 12.5
    assert compute_score(EU, s) == 87.5


def test_missing_status_raises():
    s = all_("green")
    del s["thesis_fit"]
    with pytest.raises(ValueError):
        compute_score(EU, s)


@pytest.mark.parametrize("score,expected", [(49.5, "Pass"), (50, "Hold"), (74.5, "Hold"), (75, "Invest")])
def test_threshold_boundaries(score, expected):
    assert verdict(score, EU, all_("green")) == expected


def test_heavy_red_caps_invest_at_hold():
    s = all_("green") | {"raise_milestones": "red"}       # weight 15 -> score 85
    assert compute_score(EU, s) == 85
    assert verdict(85, EU, s) == "Hold"


def test_light_red_does_not_cap():
    s = all_("green") | {"dataroom_completeness": "red"}  # weight 5 -> score 95
    assert verdict(95, EU, s) == "Invest"


def test_heavy_red_never_upgrades_a_pass():
    s = all_("red")
    assert verdict(30, EU, s) == "Pass"


def test_heavy_red_keeps_hold_as_hold():
    s = all_("amber") | {"trl_evidence": "red"}
    assert verdict(60, EU, s) == "Hold"
