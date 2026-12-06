"""Associate room: one question at a time, adapting to the founder's answers.

Turn 1 is pinned to technology readiness (deterministic template quoting the
grounded TRL evidence) so the live v1 -> v2 re-answer is reproducible.
Later turns are LLM-generated from: investor thesis (RAG), findings, transcript.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .investors import load_investor
from .llm import EXAMPLE_STARTUP, call_json, prompt_for
from .models import AnswerQuality, Finding, FlawId, Turn
from .rag import retrieve

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
MIN_QUESTIONS = 4
MAX_QUESTIONS = 6

Topic = Literal["trl_mismatch", "unsupported_performance", "revenue_mismatch",
                "raise_vs_use_of_funds", "missing_document", "commercial", "team", "market", "other"]


class AssociateOut(BaseModel):
    last_answer_quality: AnswerQuality
    last_answer_note: str
    question: str
    topic: Topic
    done: bool


def first_question(findings: list[Finding]) -> Turn:
    trl = next((f for f in findings if f.flaw_id == FlawId.TRL_MISMATCH), None)
    if trl and len(trl.evidence) >= 2:
        deck = next((e for e in trl.evidence if "deck" in e.doc.lower()), trl.evidence[0])
        other = next(e for e in trl.evidence if e is not deck)
        text = (f"Your deck says “{deck.quote.strip()}” ({deck.doc}, {deck.ref}), but your "
                f"technical report says “{other.quote.strip()}” ({other.doc}, {other.ref}). "
                "Where does your technology really stand today, and what evidence supports that?")
    else:
        text = ("Walk me through your technology readiness: what has been validated so far, with what "
                "evidence, and what is the next milestone before commercial deployment?")
    return Turn(role="associate", text=text, topic=FlawId.TRL_MISMATCH.value)


def _findings_block(findings: list[Finding]) -> str:
    if not findings:
        return "(The Analyst found no issues in the data room.)"
    lines = []
    for f in findings:
        quotes = "; ".join(f"“{e.quote.strip()}” ({e.doc} {e.ref})" for e in f.evidence)
        lines.append(f"- [{f.flaw_id.value} | {f.severity}] {f.title}. {f.why_it_matters} "
                     f"Evidence: {quotes}")
    return "\n".join(lines)


def _transcript_block(transcript: list[Turn]) -> str:
    return "\n".join(f"{'ASSOCIATE' if t.role == 'associate' else 'FOUNDER'}: {t.text}" for t in transcript)


def next_turn(investor_id: str, findings: list[Finding], transcript: list[Turn],
              use_cache: bool = True, startup: str = EXAMPLE_STARTUP) -> tuple[AnswerQuality, str, Turn | None]:
    """Assess the founder's last answer and return (quality, note, next question or None)."""
    assert transcript and transcript[-1].role == "founder", "call after the founder answers"
    asked = sum(t.role == "associate" for t in transcript)
    must_end = asked >= MAX_QUESTIONS

    inv = load_investor(investor_id)
    query = transcript[-1].text + " " + " ".join(f.title for f in findings)
    thesis = "\n\n".join(retrieve(investor_id, query, k=3))

    status = ("The interview is OVER: assess the last answer, set done=true and question to an empty string."
              if must_end else
              f"Questions asked so far: {asked}. Ask at least {MIN_QUESTIONS} and at most {MAX_QUESTIONS}.")
    system = prompt_for((PROMPTS / "associate.md").read_text(encoding="utf-8"), startup)
    user = (f"INVESTOR: {inv.name}\n\nINVESTOR PROFILE (relevant excerpts)\n{thesis}\n\n"
            f"ANALYST FINDINGS\n{_findings_block(findings)}\n\n"
            f"TRANSCRIPT SO FAR\n{_transcript_block(transcript)}\n\n{status}")
    out = call_json(system, user, AssociateOut, use_cache=use_cache)

    done = must_end or (out.done and asked >= MIN_QUESTIONS) or not out.question.strip()
    nxt = None if done else Turn(role="associate", text=out.question.strip(), topic=out.topic)
    return out.last_answer_quality, out.last_answer_note, nxt


def record_answer(investor_id: str, findings: list[Finding], transcript: list[Turn], answer: str,
                  use_cache: bool = True, startup: str = EXAMPLE_STARTUP) -> Turn | None:
    """Append the founder's answer (with its assessment) and the next question. Returns the
    next question, or None when the interview is over. Mutates `transcript`."""
    transcript.append(Turn(role="founder", text=answer))
    try:
        quality, note, nxt = next_turn(investor_id, findings, transcript, use_cache, startup)
    except Exception:
        transcript.pop()  # leave the transcript as it was, so a retry sends the same prompt
        raise
    transcript[-1].quality, transcript[-1].note = quality, note
    if nxt:
        transcript.append(nxt)
    return nxt
