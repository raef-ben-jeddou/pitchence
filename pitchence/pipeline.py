"""One full run of the three rooms for a data room version + investor.

Used by the CLI gates, warm_cache.py and (step by step) the Streamlit app.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from .analyst import AnalystResult, run_analyst
from .associate import first_question, record_answer
from .demo import answer_for
from .models import Turn
from .partner import PartnerResult, run_partner

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# (version, topic of the question, answers already given) -> founder's answer
AnswerFn = Callable[[str, str | None, list[str]], str]


class RunResult(BaseModel):
    version: str
    investor_id: str
    folder: str
    analyst: AnalystResult
    transcript: list[Turn]
    partner: PartnerResult


def dataroom_folder(version: str) -> Path:
    return DATA / version


def run_interview(version: str, investor_id: str, analyst: AnalystResult,
                  answer_fn: AnswerFn = answer_for, max_answers: int = 6,
                  use_cache: bool = True) -> list[Turn]:
    transcript = [first_question(analyst.findings)]
    for _ in range(max_answers):
        given = [t.text for t in transcript if t.role == "founder"]
        answer = answer_fn(version, transcript[-1].topic, given)
        if record_answer(investor_id, analyst.findings, transcript, answer, use_cache) is None:
            break
    return transcript


def run_full(version: str, investor_id: str, answer_fn: AnswerFn = answer_for,
             use_cache: bool = True) -> RunResult:
    folder = dataroom_folder(version)
    analyst = run_analyst(folder, use_cache)
    transcript = run_interview(version, investor_id, analyst, answer_fn, use_cache=use_cache)
    partner = run_partner(investor_id, analyst.files, analyst.findings, transcript, use_cache)
    return RunResult(version=version, investor_id=investor_id, folder=str(folder),
                     analyst=analyst, transcript=transcript, partner=partner)
