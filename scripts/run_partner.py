"""Step 4 gate: full pipeline (Analyst -> Associate with canned answers -> Partner) for
v1 and v2, printing the memo, the rubric table and the Python-computed score.

    python scripts/run_partner.py [investor_id]
"""
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from pitchence.analyst import run_analyst  # noqa: E402
from pitchence.partner import run_partner  # noqa: E402
from pitchence.scoring import VERDICT_LABELS  # noqa: E402
from run_associate import run as run_associate  # noqa: E402

ICON = {"green": "GREEN", "amber": "AMBER", "red": "RED  "}


def pipeline(version: str, investor_id: str):
    a = run_analyst(ROOT / "data" / version)
    transcript = run_associate(version, investor_id, n_answers=6)
    return run_partner(investor_id, a.files, a.findings, transcript)


def show(version: str, p):
    print(f"\n==================== {version} ====================")
    print(textwrap.fill("Thesis alignment: " + p.thesis_alignment, 110))
    for title, items in [("Strengths", p.strengths), ("Principal concerns", p.principal_concerns),
                         ("Conditions for reconsideration", p.conditions_for_reconsideration)]:
        print(f"{title}:")
        for i in items:
            print(textwrap.fill(i, 106, initial_indent="  - ", subsequent_indent="    "))
    print("Rubric:")
    for c in p.criteria:
        print(f"  {ICON[c.status]} {c.points:>5.1f}/{c.weight:<3} {c.name}")
        print(textwrap.fill(c.reason, 100, initial_indent="        ", subsequent_indent="        "))
    label = VERDICT_LABELS.get(p.verdict, "(verdict() not implemented yet)") if p.verdict else \
        "(verdict() not implemented yet)"
    print(f"SCORE {p.score:.1f}/100   VERDICT {label}")


if __name__ == "__main__":
    inv = sys.argv[1] if len(sys.argv) > 1 else "eu_climate_fund"
    results = {v: pipeline(v, inv) for v in ("v1", "v2")}
    for v, p in results.items():
        show(v, p)
    s1, s2 = results["v1"].score, results["v2"].score
    print(f"\n{inv}: v1 {s1:.1f} -> v2 {s2:.1f}  ({'RISES' if s2 > s1 else 'DOES NOT RISE'})")
    sys.exit(0 if s2 > s1 else 1)
