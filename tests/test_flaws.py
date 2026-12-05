"""THE gate (spec §6 step 2): 5/5 planted flaws found in v1, 0/5 in v2.

Live test: calls the API with the cache bypassed, so each run is a real attempt.
Run it 3 times in a row before starting UI work:
    for ($i=0; $i -lt 3; $i++) { .venv\\Scripts\\python -m pytest tests/test_flaws.py -q }
"""
from pathlib import Path

import pytest

from pitchence import llm
from pitchence.analyst import run_analyst
from pitchence.models import FlawId

DATA = Path(__file__).resolve().parent.parent / "data"
PLANTED = {FlawId.TRL_MISMATCH, FlawId.UNSUPPORTED_PERFORMANCE, FlawId.REVENUE_MISMATCH,
           FlawId.RAISE_VS_USE_OF_FUNDS, FlawId.MISSING_DOCUMENT}


def _report(result) -> str:
    lines = [f"  kept: {f.flaw_id.value} | {f.title}" for f in result.findings]
    lines += [f"  DROPPED: {f.flaw_id.value} | {reason}" for f, reason in result.dropped]
    return "\n".join(lines)


@pytest.fixture(scope="module", autouse=True)
def _scratch_cache(tmp_path_factory):
    """Write these live answers to a temporary folder, never over the recorded demo in cache/llm:
    a fresh extraction can differ slightly and would break replay of the later demo steps."""
    mp = pytest.MonkeyPatch()
    mp.setattr(llm, "CACHE_DIR", tmp_path_factory.mktemp("llm_cache"))
    yield
    mp.undo()


@pytest.fixture(scope="module")
def v1(_scratch_cache):
    return run_analyst(DATA / "v1", use_cache=False)


@pytest.fixture(scope="module")
def v2(_scratch_cache):
    return run_analyst(DATA / "v2", use_cache=False)


def test_v1_finds_all_5_flaws(v1):
    found = {f.flaw_id for f in v1.findings} & PLANTED
    assert found == PLANTED, f"missing {PLANTED - found}\n{_report(v1)}"


def test_v1_every_finding_has_evidence_for_both_sides(v1):
    for f in v1.findings:
        if f.flaw_id in PLANTED - {FlawId.MISSING_DOCUMENT}:
            assert len({e.doc for e in f.evidence}) >= 2, f"{f.flaw_id}: one-sided evidence"


def test_v2_finds_none_of_the_5(v2):
    found = {f.flaw_id for f in v2.findings} & PLANTED
    assert not found, f"v2 still flags {found}\n{_report(v2)}"
