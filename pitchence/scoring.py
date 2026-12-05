"""Deterministic scoring (spec §4). The LLM never produces a number.

score   = sum(weight x {green: 1, amber: 0.5, red: 0}) over the rubric, out of 100
verdict = thresholds on the score (<50 Pass, 50-74 Hold, >=75 Invest), with an
          override for any red criterion of weight >= 15.
"""
from __future__ import annotations

from typing import Literal

from .investors import Rubric

Status = Literal["green", "amber", "red"]
Verdict = Literal["Pass", "Hold", "Invest"]

STATUS_POINTS: dict[str, float] = {"green": 1.0, "amber": 0.5, "red": 0.0}
HOLD_THRESHOLD = 50
INVEST_THRESHOLD = 75
OVERRIDE_MIN_WEIGHT = 15

# Shown in the UI: in VC language "Pass" means "decline", which a jury may misread.
VERDICT_LABELS: dict[str, str] = {
    "Pass": "Pass (decline)",
    "Hold": "Hold / further evidence required",
    "Invest": "Invest",
}


def criterion_points(rubric: Rubric, statuses: dict[str, Status]) -> dict[str, float]:
    """Points earned per criterion id. Raises if a criterion has no status."""
    missing = [c.id for c in rubric.criteria if c.id not in statuses]
    if missing:
        raise ValueError(f"no status for criteria: {missing}")
    return {c.id: c.weight * STATUS_POINTS[statuses[c.id]] for c in rubric.criteria}


def compute_score(rubric: Rubric, statuses: dict[str, Status]) -> float:
    return sum(criterion_points(rubric, statuses).values())


def verdict(score: float, rubric: Rubric, statuses: dict[str, Status]) -> Verdict:
    """Turn the score into Pass / Hold / Invest.

    Spec §4: under 50 -> Pass, 50 to 74 -> Hold, 75 and above -> Invest, and
    "overridden to Hold if any criterion with weight of at least 15 is red".

    Read literally, that override would turn a failing Pass into a Hold, i.e. a red
    flag would IMPROVE the outcome. The approved plan reads it as a cap: a heavy
    red criterion stops an Invest, it never rescues a Pass. tests/test_scoring.py
    encodes that reading, including the threshold boundaries.

    Use the module constants (HOLD_THRESHOLD, INVEST_THRESHOLD, OVERRIDE_MIN_WEIGHT)
    rather than literal numbers. `rubric.criteria` gives each criterion's `.id` and
    `.weight`; `statuses[criterion.id]` is "green", "amber" or "red".
    """
    if score < HOLD_THRESHOLD:
        return "Pass"
    if score < INVEST_THRESHOLD:
        return "Hold"
    heavy_red = any(statuses.get(c.id) == "red" and c.weight >= OVERRIDE_MIN_WEIGHT
                    for c in rubric.criteria)
    return "Hold" if heavy_red else "Invest"
