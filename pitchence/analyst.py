"""Analyst room: extraction (LLM) -> Python rules -> semantic checks (LLM) -> grounding."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .grounding import ground
from .llm import call_json
from .models import Chunk, Claim, Evidence, Finding, FlawId, Severity
from .parsing import list_files, parse_dataroom
from .rules import find_file, run_rules

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"

CHECK_TO_FLAW = {
    "trl_vs_evidence": FlawId.TRL_MISMATCH,
    "performance_vs_evidence": FlawId.UNSUPPORTED_PERFORMANCE,
    "other": FlawId.OTHER,
}
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


class ClaimList(BaseModel):
    claims: list[Claim]


class SemanticFinding(BaseModel):
    check_id: Literal["trl_vs_evidence", "performance_vs_evidence", "other"]
    severity: Severity
    title: str
    why_it_matters: str
    required_action: str
    evidence: list[Evidence]


class SemanticResult(BaseModel):
    findings: list[SemanticFinding]


class AnalystResult(BaseModel):
    files: list[str]
    claims: list[Claim]
    findings: list[Finding]
    dropped: list[tuple[Finding, str]]


def _render(chunks: list[Chunk]) -> str:
    return "\n\n".join(f"=== {c.doc} | {c.ref} ===\n{c.text.strip()}" for c in chunks)


def extract_claims(deck_chunks: list[Chunk], use_cache: bool = True) -> list[Claim]:
    if not deck_chunks:
        return []
    system = (PROMPTS / "analyst_extract.md").read_text(encoding="utf-8")
    return call_json(system, _render(deck_chunks), ClaimList, use_cache=use_cache).claims


def semantic_checks(deck_chunks: list[Chunk], tech_chunks: list[Chunk],
                    use_cache: bool = True) -> list[Finding]:
    if not deck_chunks or not tech_chunks:
        return []
    system = (PROMPTS / "analyst_semantic.md").read_text(encoding="utf-8")
    user = ("PITCH DECK\n\n" + _render(deck_chunks)
            + "\n\nTECHNICAL DOCUMENTS\n\n" + _render(tech_chunks))
    result = call_json(system, user, SemanticResult, use_cache=use_cache, effort="high")
    return [Finding(flaw_id=CHECK_TO_FLAW[s.check_id], severity=s.severity, title=s.title,
                    why_it_matters=s.why_it_matters, required_action=s.required_action,
                    evidence=s.evidence, source="llm")
            for s in result.findings]


def run_analyst(folder: Path, use_cache: bool = True) -> AnalystResult:
    folder = Path(folder)
    files = list_files(folder)
    chunks = parse_dataroom(folder)
    deck = find_file("pitch_deck", files)
    deck_chunks = [c for c in chunks if c.doc == deck]
    tech_chunks = [c for c in chunks if c.doc != deck and c.doc.lower().endswith(".pdf")]

    claims = extract_claims(deck_chunks, use_cache)
    candidates = run_rules(claims, folder, files) + semantic_checks(deck_chunks, tech_chunks, use_cache)
    kept, dropped = ground(candidates, chunks, files)
    kept.sort(key=lambda f: SEVERITY_ORDER[f.severity])
    return AnalystResult(files=files, claims=claims, findings=kept, dropped=dropped)
