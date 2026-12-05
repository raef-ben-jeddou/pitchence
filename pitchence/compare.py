"""Before / after: what changed between two runs scored with the same rubric.

Everything here is deterministic. "What the founder changed" is found by locating,
in the v2 documents, the sentence or row that replaced each quote cited in a v1
finding. "Why it holds up better" is the Analyst check that now passes.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

from pydantic import BaseModel

from .grounding import normalise
from .models import Chunk, Evidence, Finding, FlawId, Turn
from .parsing import list_files, parse_dataroom
from .partner import ANALYST_CHECKS
from .rules import DOC_LABELS, REQUIRED_DOCS
from .scoring import VERDICT_LABELS

HOW_FOUND = {
    "rule": "Python cross-check of the numbers across documents",
    "llm": "AI check of the deck's claim against the technical evidence, with every quote verified on its page",
}
MISSING_DOC_HOW = "Python checklist of the documents an investor expects in a data room"


class Change(BaseModel):
    doc: str
    ref: str
    before: str
    after: str


class FlawResolution(BaseModel):
    flaw_id: FlawId
    title: str
    severity: str
    original_weakness: str          # the finding's why_it_matters
    how_found: str
    evidence: list[Evidence]        # v1 quotes, both sides
    changes: list[Change]           # what the founder changed
    resolved: bool
    why_stronger: str


class CriterionDelta(BaseModel):
    criterion_id: str
    name: str
    weight: int
    before: str
    after: str
    points_before: float
    points_after: float
    reason_before: str
    reason_after: str

    @property
    def delta(self) -> float:
        return self.points_after - self.points_before


class AnswerDelta(BaseModel):
    question_before: str
    question_after: str
    answer_before: str
    answer_after: str
    quality_before: str | None
    quality_after: str | None
    note_before: str | None
    note_after: str | None


class Comparison(BaseModel):
    investor_id: str
    score_before: float
    score_after: float
    verdict_before: str | None
    verdict_after: str | None
    criteria: list[CriterionDelta]
    flaws: list[FlawResolution]
    answer: AnswerDelta | None

    @property
    def verdict_label_before(self) -> str:
        return VERDICT_LABELS.get(self.verdict_before or "", "-")

    @property
    def verdict_label_after(self) -> str:
        return VERDICT_LABELS.get(self.verdict_after or "", "-")


# ---------------------------------------------------------------------------
# Locating what replaced a quote
# ---------------------------------------------------------------------------

def _v2_name(doc: str, before_version: str, after_version: str) -> str:
    return doc.replace(f"_{before_version}", f"_{after_version}")


def _sentences(text: str) -> list[str]:
    """Sentences of a PDF page. Wrapped lines are re-joined; short lines with no end
    punctuation (slide titles, footers) stay on their own."""
    segments, cur = [], ""
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        standalone = not cur and len(s) < 45 and not s.endswith((".", "!", "?"))
        if standalone:
            segments.append(s)
            continue
        cur = f"{cur} {s}".strip()
        if s.endswith((".", "!", "?", ")")):
            segments.append(cur)
            cur = ""
    if cur:
        segments.append(cur)
    out = []
    for seg in segments:
        out += [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9€])", seg) if x.strip()]
    return out


def _best_match(quote: str, candidates: list[str]) -> str | None:
    q = normalise(quote)
    scored = [(difflib.SequenceMatcher(None, q, normalise(c)).ratio(), c) for c in candidates]
    scored = [x for x in scored if x[0] > 0.3]
    return max(scored)[1] if scored else None


def _replacement(ev: Evidence, after_chunks: list[Chunk], after_doc: str) -> tuple[str, str] | None:
    """(ref, text) in the v2 doc that corresponds to this v1 quote."""
    if "!" in ev.ref:  # spreadsheet row: rows can move, so match on the row label first
        sheet = ev.ref.split("!")[0]
        rows = [c for c in after_chunks if c.doc == after_doc and c.ref.startswith(sheet + "!")]
        label = ev.quote.split("|")[0].strip().lower()
        same_label = [c for c in rows if c.text.split("|")[0].strip().lower() == label]
        pick = same_label[0] if same_label else None
        if pick is None:
            best = _best_match(ev.quote, [c.text for c in rows])
            pick = next((c for c in rows if c.text == best), None)
        return (pick.ref, pick.text) if pick else None
    page = next((c for c in after_chunks if c.doc == after_doc and c.ref == ev.ref), None)
    if page is None:
        return None
    best = _best_match(ev.quote, _sentences(page.text))
    return (ev.ref, best) if best else None


def flaw_resolutions(before: list[Finding], after: list[Finding], before_version: str,
                     after_version: str, after_folder: Path) -> list[FlawResolution]:
    after_chunks = parse_dataroom(after_folder)
    after_files = list_files(after_folder)
    still_open = {f.flaw_id for f in after}
    out = []
    for f in before:
        changes: list[Change] = []
        if f.flaw_id == FlawId.MISSING_DOCUMENT:
            kws = REQUIRED_DOCS.get(f.missing_doc or "", ())
            added = [x for x in after_files if any(k in x.lower() for k in kws)]
            if added:
                changes.append(Change(doc="data room", ref="file list",
                                      before=f"No {DOC_LABELS.get(f.missing_doc, 'document')}",
                                      after="Added: " + ", ".join(added)))
            how = MISSING_DOC_HOW
        else:
            for ev in f.evidence:
                doc2 = _v2_name(ev.doc, before_version, after_version)
                rep = _replacement(ev, after_chunks, doc2)
                if rep and normalise(rep[1]) != normalise(ev.quote):
                    changes.append(Change(doc=doc2, ref=rep[0], before=ev.quote.strip(), after=rep[1]))
            how = HOW_FOUND[f.source]
        resolved = f.flaw_id not in still_open
        why = (("Check now passes: " + ANALYST_CHECKS[f.flaw_id]) if resolved and f.flaw_id in ANALYST_CHECKS
               else "Resolved." if resolved else "Still flagged by the Analyst in the new version.")
        out.append(FlawResolution(
            flaw_id=f.flaw_id, title=f.title, severity=f.severity, original_weakness=f.why_it_matters,
            how_found=how, evidence=f.evidence, changes=changes, resolved=resolved, why_stronger=why))
    return out


# ---------------------------------------------------------------------------
# Whole-run comparison
# ---------------------------------------------------------------------------

def _first_answer(transcript: list[Turn]) -> tuple[str, Turn | None]:
    q = transcript[0].text if transcript else ""
    a = next((t for t in transcript if t.role == "founder"), None)
    return q, a


def compare(before, after) -> Comparison:
    """`before` / `after` are pipeline.RunResult objects for the same investor."""
    assert before.investor_id == after.investor_id, "compare runs scored with the same rubric"
    pb, pa = before.partner, after.partner
    after_by_id = {c.criterion_id: c for c in pa.criteria}
    criteria = [CriterionDelta(
        criterion_id=c.criterion_id, name=c.name, weight=c.weight,
        before=c.status, after=after_by_id[c.criterion_id].status,
        points_before=c.points, points_after=after_by_id[c.criterion_id].points,
        reason_before=c.reason, reason_after=after_by_id[c.criterion_id].reason) for c in pb.criteria]

    qb, ab = _first_answer(before.transcript)
    qa, aa = _first_answer(after.transcript)
    answer = AnswerDelta(
        question_before=qb, question_after=qa,
        answer_before=ab.text if ab else "", answer_after=aa.text if aa else "",
        quality_before=ab.quality if ab else None, quality_after=aa.quality if aa else None,
        note_before=ab.note if ab else None, note_after=aa.note if aa else None,
    ) if ab and aa else None

    return Comparison(
        investor_id=before.investor_id, score_before=pb.score, score_after=pa.score,
        verdict_before=pb.verdict, verdict_after=pa.verdict, criteria=criteria,
        flaws=flaw_resolutions(before.analyst.findings, after.analyst.findings,
                               before.version, after.version, Path(after.folder)),
        answer=answer)
