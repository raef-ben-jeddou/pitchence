"""Offline tests: parsing, Python rules, grounding. No API calls."""
from pathlib import Path

import pytest

from pitchence.grounding import ground, normalise, normalise_ref, quote_in_text
from pitchence.models import Claim, Evidence, Finding, FlawId
from pitchence.parsing import list_files, parse_dataroom
from pitchence.rules import parse_money, run_rules

DATA = Path(__file__).resolve().parent.parent / "data"


def claims_for(v: str) -> list[Claim]:
    """What a correct extraction of the deck would return (hand-written)."""
    rev = "€120k" if v == "v1" else "€80k"
    return [
        Claim(metric="revenue", year=2025, value=rev, doc=f"deck_{v}.pdf", ref="p.6",
              quote=f"Revenue 2025: {rev} (feasibility studies and engineering services)."),
        Claim(metric="raise_amount", value="€800k", doc=f"deck_{v}.pdf", ref="page 10",
              quote="We are raising €800k in a pre-seed / seed round."),
    ]


def analyse_rules(v: str):
    folder = DATA / v
    files = list_files(folder)
    chunks = parse_dataroom(folder)
    return ground(run_rules(claims_for(v), folder, files), chunks, files)


# --- helpers ---------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("€120k", 120000), ("€800k", 800000), ("80,000", 80000), ("€1.2M", 1_200_000),
    ("Revenue 2025: €120k", 120000), ("550k EUR", 550000),
])
def test_parse_money(text, expected):
    assert parse_money(text) == expected


def test_normalise_handles_linebreaks_ligatures_and_quotes():
    assert normalise("ready for\nindustrial   deployﬁ") == "ready for industrial deployfi"
    assert normalise("“TRL 7” – ready.") == 'trl 7" - ready'


def test_normalise_ref():
    assert normalise_ref("page 4") == "p.4"
    assert normalise_ref("p. 10") == "p.10"
    assert normalise_ref("4") == "p.4"
    assert normalise_ref("P&L!R12") == "P&L!R12"


def test_quote_with_ellipsis():
    text = "Technology readiness: TRL 7, ready for industrial deployment."
    assert quote_in_text("Technology readiness: ... ready for industrial deployment", text)
    assert not quote_in_text("ready for industrial deployment ... Technology readiness", text)


# --- rules on the real data room ---------------------------------------------

def test_v1_rules_find_flaws_3_4_5():
    kept, dropped = analyse_rules("v1")
    ids = {f.flaw_id for f in kept}
    assert ids == {FlawId.REVENUE_MISMATCH, FlawId.RAISE_VS_USE_OF_FUNDS, FlawId.MISSING_DOCUMENT}, dropped
    missing = [f for f in kept if f.flaw_id == FlawId.MISSING_DOCUMENT]
    assert [f.missing_doc for f in missing] == ["cap_table"]
    rev = next(f for f in kept if f.flaw_id == FlawId.REVENUE_MISMATCH)
    assert {e.doc for e in rev.evidence} == {"deck_v1.pdf", "financials_v1.xlsx"}  # both sides
    assert any(e.ref == "P&L!R12" for e in rev.evidence)


def test_v2_rules_find_nothing():
    kept, dropped = analyse_rules("v2")
    assert kept == [] and dropped == []


# --- grounding -----------------------------------------------------------------

def _chunks_files(v="v1"):
    folder = DATA / v
    return parse_dataroom(folder), list_files(folder)


def test_fabricated_quote_is_dropped():
    chunks, files = _chunks_files()
    fake = Finding(flaw_id=FlawId.TRL_MISMATCH, severity="high", title="t", why_it_matters="w",
                   required_action="a", source="llm",
                   evidence=[Evidence(doc="deck_v1.pdf", ref="p.4", quote="TRL 9, certified by TÜV")])
    kept, dropped = ground([fake], chunks, files)
    assert kept == [] and "quote not found" in dropped[0][1]


def test_quote_on_wrong_page_is_dropped():
    chunks, files = _chunks_files()
    wrong_page = Finding(flaw_id=FlawId.TRL_MISMATCH, severity="high", title="t", why_it_matters="w",
                         required_action="a",
                         evidence=[Evidence(doc="deck_v1.pdf", ref="p.3",
                                            quote="TRL 7, ready for industrial deployment")])
    assert ground([wrong_page], chunks, files)[0] == []


def test_real_quote_across_wrapped_lines_is_kept():
    chunks, files = _chunks_files()
    real = Finding(flaw_id=FlawId.TRL_MISMATCH, severity="high", title="t", why_it_matters="w",
                   required_action="a",
                   evidence=[Evidence(doc="deck_v1.pdf", ref="page 4",
                                      quote="Technology readiness: TRL 7, ready for industrial deployment."),
                             Evidence(doc="tech_report_v1.pdf", ref="p.2",
                                      quote="No outdoor or field testing has been performed to date.")])
    kept, _ = ground([real], chunks, files)
    assert len(kept) == 1 and kept[0].evidence[0].ref == "p.4"


def test_missing_doc_finding_dropped_if_doc_present():
    chunks, files = _chunks_files("v2")
    bogus = Finding(flaw_id=FlawId.MISSING_DOCUMENT, severity="medium", title="Missing cap table",
                    why_it_matters="w", required_action="a", missing_doc="cap_table")
    assert ground([bogus], chunks, files)[0] == []
