"""Investor archetypes: profile.md (thesis text for RAG) + rubric.json (scoring)."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, model_validator

INVESTORS_DIR = Path(__file__).resolve().parent.parent / "investors"
INVESTOR_IDS = ("eu_climate_fund", "tn_grant_jury", "angel")


class Criterion(BaseModel):
    id: str
    name: str
    weight: int
    green: str
    red: str
    amber: str | None = None  # optional: spell out the middle ground where it is easy to over-credit


class Rubric(BaseModel):
    investor_id: str
    name: str
    criteria: list[Criterion]

    @model_validator(mode="after")
    def _weights_sum_to_100(self):
        total = sum(c.weight for c in self.criteria)
        if total != 100:
            raise ValueError(f"{self.investor_id}: rubric weights sum to {total}, not 100")
        if len({c.id for c in self.criteria}) != len(self.criteria):
            raise ValueError(f"{self.investor_id}: duplicate criterion ids")
        return self


class Investor(BaseModel):
    id: str
    name: str
    profile_md: str
    rubric: Rubric

    def sections(self) -> list[tuple[str, str]]:
        """(heading, body) for each '## ' section of profile.md."""
        parts = re.split(r"^## +", self.profile_md, flags=re.M)[1:]
        return [(p.split("\n", 1)[0].strip(), p.split("\n", 1)[1].strip()) for p in parts]


@lru_cache(maxsize=None)
def load_investor(investor_id: str) -> Investor:
    folder = INVESTORS_DIR / investor_id
    rubric = Rubric.model_validate_json((folder / "rubric.json").read_text(encoding="utf-8"))
    if rubric.investor_id != investor_id:
        raise ValueError(f"rubric.json investor_id {rubric.investor_id!r} != folder {investor_id!r}")
    return Investor(id=investor_id, name=rubric.name,
                    profile_md=(folder / "profile.md").read_text(encoding="utf-8"), rubric=rubric)


def all_investors() -> list[Investor]:
    return [load_investor(i) for i in INVESTOR_IDS]
