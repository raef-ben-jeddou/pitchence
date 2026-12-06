"""Partner room: IC memo + per-criterion status from the LLM; score and verdict in Python."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, create_model

from .associate import _findings_block, _transcript_block
from .investors import Rubric, load_investor
from .llm import EXAMPLE_STARTUP, LLMError, call_json, prompt_for
from .models import Finding, FlawId, Turn
from .scoring import Status, compute_score, criterion_points, verdict

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
SIMULATED_FOOTER = ("Illustrative simulated output, not a real investment recommendation or commitment.")


class CriterionResult(BaseModel):
    criterion_id: str
    name: str
    weight: int
    status: Status
    reason: str
    points: float


class PartnerResult(BaseModel):
    investor_id: str
    thesis_alignment: str
    strengths: list[str]
    principal_concerns: list[str]
    conditions_for_reconsideration: list[str]
    criteria: list[CriterionResult]
    score: float
    verdict: str | None  # None until scoring.verdict() is implemented


def _output_schema(rubric: Rubric) -> type[BaseModel]:
    """Memo schema whose criterion_id is a closed Literal of this rubric's ids."""
    ids = tuple(c.id for c in rubric.criteria)
    assessment = create_model(
        f"Assessment_{rubric.investor_id}",
        criterion_id=(Literal[ids], ...), status=(Status, ...), reason=(str, ...))
    return create_model(
        f"PartnerOut_{rubric.investor_id}",
        thesis_alignment=(str, ...), strengths=(list[str], ...),
        principal_concerns=(list[str], ...), conditions_for_reconsideration=(list[str], ...),
        criteria=(list[assessment], ...))


ANALYST_CHECKS: dict[FlawId, str] = {
    FlawId.TRL_MISMATCH: "The technology readiness claimed in the deck matches the test evidence in the technical documents.",
    FlawId.UNSUPPORTED_PERFORMANCE: "Every performance claim in the deck is backed by measured test data in the technical documents.",
    FlawId.REVENUE_MISMATCH: "Revenue figures in the deck match the financial model.",
    FlawId.RAISE_VS_USE_OF_FUNDS: "The amount raised matches the use-of-funds total.",
    FlawId.MISSING_DOCUMENT: "All required documents (deck, financials, technical report, use of funds, cap table) are present.",
}


def _checks_block(findings: list[Finding]) -> str:
    """Deterministic PASSED/FAILED list of the Analyst's checks, so the Partner does not have
    to infer a pass from the absence of a finding."""
    failed = {f.flaw_id for f in findings}
    return "\n".join(f"- {'FAILED' if fid in failed else 'PASSED'}: {text}"
                     for fid, text in ANALYST_CHECKS.items())


def _rubric_block(rubric: Rubric) -> str:
    return "\n".join(f"- {c.id} | {c.name} (weight {c.weight}). Green: {c.green}"
                     + (f" Amber: {c.amber}" if c.amber else "") + f" Red: {c.red}"
                     for c in rubric.criteria)


def run_partner(investor_id: str, files: list[str], findings: list[Finding], transcript: list[Turn],
                use_cache: bool = True, startup: str = EXAMPLE_STARTUP) -> PartnerResult:
    inv = load_investor(investor_id)
    schema = _output_schema(inv.rubric)
    graded = "\n".join(
        f"{'ASSOCIATE' if t.role == 'associate' else 'FOUNDER'}: {t.text}"
        + (f"\n  [Associate's assessment: {t.quality}. {t.note}]" if t.quality else "")
        for t in transcript) or _transcript_block(transcript)
    user = (f"INVESTOR PROFILE\n{inv.profile_md}\n\nRUBRIC\n{_rubric_block(inv.rubric)}\n\n"
            f"DATA ROOM FILES\n{', '.join(files)}\n\n"
            f"ANALYST CHECKS (run on the documents)\n{_checks_block(findings)}\n\n"
            f"ANALYST FINDINGS\n{_findings_block(findings)}\n\n"
            f"INTERVIEW TRANSCRIPT\n{graded}")
    system = prompt_for((PROMPTS / "partner.md").read_text(encoding="utf-8"), startup)

    for attempt in range(2):
        out = call_json(system, user, schema, use_cache=use_cache and attempt == 0, effort="high")
        statuses: dict[str, Status] = {}
        reasons: dict[str, str] = {}
        for a in out.criteria:            # first assessment per criterion wins
            statuses.setdefault(a.criterion_id, a.status)
            reasons.setdefault(a.criterion_id, a.reason)
        if len(statuses) == len(inv.rubric.criteria):
            break
    else:
        missing = {c.id for c in inv.rubric.criteria} - set(statuses)
        raise LLMError(f"Partner skipped rubric criteria: {missing}")

    points = criterion_points(inv.rubric, statuses)
    score = compute_score(inv.rubric, statuses)
    try:
        v = verdict(score, inv.rubric, statuses)
    except NotImplementedError:
        v = None
    return PartnerResult(
        investor_id=investor_id, thesis_alignment=out.thesis_alignment, strengths=out.strengths,
        principal_concerns=out.principal_concerns,
        conditions_for_reconsideration=out.conditions_for_reconsideration,
        criteria=[CriterionResult(criterion_id=c.id, name=c.name, weight=c.weight,
                                  status=statuses[c.id], reason=reasons[c.id], points=points[c.id])
                  for c in inv.rubric.criteria],
        score=score, verdict=v)
