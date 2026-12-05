"""Offline: before/after change detection on the real data rooms (no API calls)."""
from pathlib import Path

from pitchence.compare import _sentences, flaw_resolutions
from pitchence.grounding import ground
from pitchence.models import Evidence, Finding, FlawId
from pitchence.parsing import list_files, parse_dataroom
from pitchence.rules import run_rules

from test_rules_grounding import claims_for

DATA = Path(__file__).resolve().parent.parent / "data"


def v1_findings():
    folder = DATA / "v1"
    files, chunks = list_files(folder), parse_dataroom(folder)
    rule_findings = run_rules(claims_for("v1"), folder, files)
    trl = Finding(flaw_id=FlawId.TRL_MISMATCH, severity="high", title="TRL overstated",
                  why_it_matters="w", required_action="a", source="llm", evidence=[
                      Evidence(doc="deck_v1.pdf", ref="p.4",
                               quote="Technology readiness: TRL 7, ready for industrial deployment."),
                      Evidence(doc="tech_report_v1.pdf", ref="p.2",
                               quote="Current readiness: laboratory validation (TRL 4 to 5).")])
    kept, dropped = ground(rule_findings + [trl], chunks, files)
    assert not dropped
    return kept


def by_id(resolutions):
    return {r.flaw_id: r for r in resolutions}


def test_sentences_keep_titles_and_footers_apart():
    text = "Technology\nTechnology readiness: TRL 5 lab-validated; next milestone: 6-month\nindustrial pilot.\nTerraVolt (fictional) | page 4\n"
    assert _sentences(text) == ["Technology",
                                "Technology readiness: TRL 5 lab-validated; next milestone: 6-month industrial pilot.",
                                "TerraVolt (fictional) | page 4"]


def test_all_resolved_with_the_right_changes():
    res = by_id(flaw_resolutions(v1_findings(), [], "v1", "v2", DATA / "v2"))
    assert all(r.resolved for r in res.values())

    trl = res[FlawId.TRL_MISMATCH]
    assert len(trl.changes) == 1                      # tech report did not change, only the deck
    assert trl.changes[0].doc == "deck_v2.pdf" and "TRL 5" in trl.changes[0].after

    rev = res[FlawId.REVENUE_MISMATCH]
    assert [c.doc for c in rev.changes] == ["deck_v2.pdf"] and "€80k" in rev.changes[0].after

    raise_ = res[FlawId.RAISE_VS_USE_OF_FUNDS]
    assert [c.doc for c in raise_.changes] == ["use_of_funds_v2.xlsx"]
    assert "800000" in raise_.changes[0].after

    cap = res[FlawId.MISSING_DOCUMENT]
    assert cap.changes[0].after == "Added: cap_table_v2.xlsx"
    assert cap.why_stronger.startswith("Check now passes")


def test_unresolved_flaw_is_reported():
    before = v1_findings()
    still = [f for f in before if f.flaw_id == FlawId.REVENUE_MISMATCH]
    res = by_id(flaw_resolutions(before, still, "v1", "v2", DATA / "v2"))
    assert not res[FlawId.REVENUE_MISMATCH].resolved
    assert res[FlawId.TRL_MISMATCH].resolved
