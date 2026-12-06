"""Prompts name the founder's own startup, and the TerraVolt demo still replays offline."""
from pathlib import Path

import pytest

from pitchence import llm
from pitchence.analyst import run_analyst
from pitchence.associate import first_question, record_answer
from pitchence.demo import answer_for
from pitchence.partner import run_partner

ROOT = Path(__file__).resolve().parent.parent
PROMPT_FILES = [ROOT / "prompts" / "associate.md", ROOT / "prompts" / "partner.md"]


@pytest.mark.parametrize("path", PROMPT_FILES, ids=lambda p: p.name)
def test_example_prompt_is_unchanged(path):
    text = path.read_text(encoding="utf-8")
    assert llm.prompt_for(text) is text
    assert llm.prompt_for(text, "TerraVolt") is text


@pytest.mark.parametrize("path", PROMPT_FILES, ids=lambda p: p.name)
def test_uploaded_startup_replaces_the_example_name(path):
    out = llm.prompt_for(path.read_text(encoding="utf-8"), "Saqiya")
    assert "TerraVolt" not in out
    assert "Saqiya" in out
    assert "Saqiya, a fictional startup" not in out


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_terravolt_demo_replays_offline(version):
    """Every recorded step of the example is still found: the prompts' cache keys didn't change."""
    llm.set_replay(True)
    try:
        a = run_analyst(ROOT / "data" / version)
        transcript = [first_question(a.findings)]
        while True:
            given = [t.text for t in transcript if t.role == "founder"]
            if record_answer("eu_climate_fund", a.findings, transcript,
                             answer_for(version, transcript[-1].topic, given)) is None:
                break
        p = run_partner("eu_climate_fund", a.files, a.findings, transcript)
        assert p.score == (10 if version == "v1" else 85)
    finally:
        llm.set_replay(None)
