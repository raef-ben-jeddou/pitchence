"""Fixed founder advice per flaw type, in the Founder Kit's "Do this instead" format.

Written once, not generated: identical on every run, and no AI call is needed to show it.
"""
from __future__ import annotations

from pydantic import BaseModel

from .models import FlawId


class Advice(BaseModel):
    do: list[str]   # "Do this instead" steps, general to the flaw type
    rule: str       # the one-line rule to remember


ADVICE: dict[FlawId, Advice] = {
    FlawId.REVENUE_MISMATCH: Advice(
        do=["Keep one master metrics sheet and copy every figure from it.",
            "Date each figure and say how it was calculated.",
            "Check the deck against the financial model before every send."],
        rule="One number, one source, everywhere."),
    FlawId.RAISE_VS_USE_OF_FUNDS: Advice(
        do=["State the amount you raise once, and make the use-of-funds table add up to it.",
            "Tie each budget line to one of 3 to 5 milestones the money pays for."],
        rule="The ask and the plan must add up."),
    FlawId.MISSING_DOCUMENT: Advice(
        do=["Open the data room before the first meeting: company papers, contracts, IP assignments.",
            "Go through a data room checklist so nothing is missing when diligence starts."],
        rule="Every strong answer points to a document."),
    FlawId.TRL_MISMATCH: Advice(
        do=["Claim the readiness level your test reports prove today, not the one you are aiming for.",
            "Put the report and page next to the claim in the deck."],
        rule="Claim what you can prove; show where the proof is."),
    FlawId.UNSUPPORTED_PERFORMANCE: Advice(
        do=["Quote only performance figures that a test report shows.",
            "Say how the number was measured (lab, field, certified) right next to it."],
        rule="A number without its test is a promise, not a result."),
    FlawId.OTHER: Advice(
        do=["Fix the source document, then check the deck and the model say the same thing."],
        rule="Every claim backed by a document."),
}


def advice_for(flaw_id: FlawId | str) -> Advice:
    return ADVICE.get(FlawId(flaw_id), ADVICE[FlawId.OTHER])
