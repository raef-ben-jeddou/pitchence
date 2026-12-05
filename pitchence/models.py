"""Shared data types passed between rooms."""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class FlawId(str, Enum):
    """The five planted flaws, plus 'other' for anything else the Analyst finds."""
    TRL_MISMATCH = "trl_mismatch"
    UNSUPPORTED_PERFORMANCE = "unsupported_performance"
    REVENUE_MISMATCH = "revenue_mismatch"
    RAISE_VS_USE_OF_FUNDS = "raise_vs_use_of_funds"
    MISSING_DOCUMENT = "missing_document"
    OTHER = "other"


Severity = Literal["high", "medium", "low"]


class Evidence(BaseModel):
    doc: str                      # file name, e.g. deck_v1.pdf
    ref: str                      # "p.4" for PDFs, "P&L!R12" for xlsx, "data room" for missing docs
    quote: str


class Finding(BaseModel):
    flaw_id: FlawId
    severity: Severity
    title: str
    why_it_matters: str
    required_action: str
    evidence: list[Evidence] = Field(default_factory=list)
    source: Literal["rule", "llm"] = "rule"
    missing_doc: str | None = None  # REQUIRED_DOCS key, only for MISSING_DOCUMENT


Metric = Literal["revenue", "raise_amount", "trl_claimed", "performance_gain_pct", "other"]


class Claim(BaseModel):
    """A claim or number extracted from a document by the LLM (Analyst step 1)."""
    metric: Metric
    year: int | None = None
    value: str                    # as written, e.g. "€120k"
    doc: str
    ref: str
    quote: str                    # verbatim sentence containing the value


class Chunk(BaseModel):
    """One unit of parsed text that a quote can be grounded against."""
    doc: str
    ref: str
    text: str


AnswerQuality = Literal["strong", "partial", "evasive"]


class Turn(BaseModel):
    role: Literal["associate", "founder"]
    text: str
    topic: str | None = None              # associate turns: flaw_id or business topic
    quality: AnswerQuality | None = None  # founder turns: Associate's assessment
    note: str | None = None               # founder turns: why that assessment


class Session(BaseModel):
    dataroom_version: str
    investor_id: str
    files: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    dropped_findings: list[Finding] = Field(default_factory=list)
    transcript: list[Turn] = Field(default_factory=list)
    rubric_results: dict = Field(default_factory=dict)
