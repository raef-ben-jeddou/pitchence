"""Canned founder answers for the demo, the CLI gates and warm_cache.py.

Answers are keyed by the topic of the Associate's question, so a rehearsal with
canned answers stays on-topic even though the Associate's questions adapt.
The TRL answer pair is the spec's live re-answer (v1 weak, v2 fixed).
"""
from __future__ import annotations

TRL_ANSWER = {
    "v1": "Our technology has been validated and is ready for industrial deployment.",
    "v2": ("We have completed laboratory validation and reached TRL 5. Our next milestone is a "
           "six-month industrial pilot with two prospective customers to validate reliability and "
           "operating economics before commercial deployment."),
}

ANSWERS: dict[str, dict[str, list[str]]] = {
    "v1": {
        "trl_mismatch": [
            TRL_ANSWER["v1"],
            "Our lab results are very strong, so we are confident the modules will perform the same in "
            "the field. Field testing will come later.",
        ],
        "unsupported_performance": [
            "The 30% figure comes from our projections for the full module on a real roof, based on "
            "how good our lab cells are.",
        ],
        "revenue_mismatch": [
            "Revenue for 2025 is about €120k from feasibility studies and engineering services.",
        ],
        "raise_vs_use_of_funds": [
            "We are raising €800k. Most of it goes to R&D, the pilot, hiring and operations.",
        ],
        "missing_document": [
            "The three founders own the company; we have not formalised the cap table yet.",
        ],
        "commercial": [
            "We have two letters of intent from industrial sites in Sousse and Sfax, and they are very "
            "excited about the technology.",
        ],
        "team": [
            "The team has strong research and industrial experience, so we are confident.",
            "I am the CEO and I have a PhD, and a lot of research experience in solar.",
        ],
        "market": ["The market is huge: every factory roof in North Africa is a potential customer."],
        "other": ["We will clarify that in the next version of the deck."],
    },
    "v2": {
        "trl_mismatch": [
            TRL_ANSWER["v2"],
            "The evidence is in the technical report: 1 cm2 lab cells under standard test conditions, "
            "repeated on 12 cells, and 500 hours of damp-heat stability. We have no field data yet; the "
            "pilot is designed to produce it.",
        ],
        "unsupported_performance": [
            "Our lab cells delivered 18% more power than reference silicon cells under standard test "
            "conditions, averaged over 12 cells (Table 2 of the technical report). The pilot will measure "
            "the module-level gain on real roofs.",
            "We do not yet know the module-level gain; it will be lower than the cell figure because of "
            "interconnection losses. Measuring it is the first deliverable of the pilot.",
        ],
        "revenue_mismatch": [
            "Revenue for 2025 is €80k, the same figure in the deck and in the financial model.",
            "The €80k is €50k from feasibility studies and €30k from engineering services, all invoiced "
            "to three Tunisian manufacturers.",
        ],
        "raise_vs_use_of_funds": [
            "We are raising €800k: €230k for stability work, €250k for the two-site pilot, €200k for four "
            "engineering hires in Sousse, €80k for IEC 61215 pre-certification and €40k for operations. "
            "Each line is tied to a milestone in the use-of-funds table.",
            "The round takes us to three milestones: 1,000 hours of damp-heat at month 6, pilot data from "
            "two customers at month 12, and a pre-certification report at month 15. That is what the next "
            "round will be raised on.",
        ],
        "missing_document": [
            "The cap table is in the data room: the three founders hold 90% and a 10% ESOP pool is reserved.",
        ],
        "commercial": [
            "We have two letters of intent from sites in Sousse and Sfax, and both have agreed to host the "
            "paid six-month pilot; the pilot fees are in our 2026 plan at €90k.",
            "The letters of intent are not binding yet. We are negotiating pilot agreements in which each "
            "site pays €45k, and we expect to sign them within the first two months after closing.",
        ],
        "team": [
            "Our CTO ran process engineering at a European cell manufacturer, and our COO has ten years of "
            "industrial operations in Tunisia.",
            "I am the CEO: I hold a PhD in materials science and spent eight years in photovoltaic research "
            "before founding TerraVolt. The three of us have worked together full time since 2023.",
            "Our first hires are two process engineers and an installation lead; the university lab in "
            "Monastir gives us access to characterisation equipment.",
        ],
        "market": [
            "We start with textile, food-processing and automotive-component plants in Tunisia, where "
            "roof space is the binding constraint, then Morocco and Egypt.",
        ],
        "other": ["That is covered in the data room; I can walk you through the exact page."],
    },
}


def answer_for(version: str, topic: str | None, already_given: list[str]) -> str:
    """First not-yet-used canned answer for this topic (falls back to 'other')."""
    pools = ANSWERS[version]
    for key in (topic or "other", "other"):
        for a in pools.get(key, []):
            if a not in already_given:
                return a
    return pools["other"][0]
