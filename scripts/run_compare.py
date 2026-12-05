"""Step 5 gate: before/after for one investor. Exit 0 only if all v1 flaws are
resolved in v2 and the score rises.

    python scripts/run_compare.py [investor_id]
"""
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pitchence.compare import compare  # noqa: E402
from pitchence.pipeline import run_full  # noqa: E402

W = 108


def wrap(text, indent="    "):
    return textwrap.fill(text, W, initial_indent=indent, subsequent_indent=indent + "  ")


def main(inv: str) -> int:
    c = compare(run_full("v1", inv), run_full("v2", inv))
    print(f"\n#### {inv}:  {c.score_before:.1f} ({c.verdict_label_before})  ->  "
          f"{c.score_after:.1f} ({c.verdict_label_after})\n")

    print("RUBRIC (same rubric, re-scored)")
    for d in c.criteria:
        arrow = "  " if d.before == d.after else "->"
        print(f"  {d.name:<45} {d.before:>5} {arrow} {d.after:<5}  {d.delta:+5.1f} / {d.weight}")

    print("\nFLAWS")
    for f in c.flaws:
        print(f"[{'RESOLVED' if f.resolved else 'OPEN'}] {f.title}")
        print(wrap("Original weakness: " + f.original_weakness))
        print(wrap("How the AI found it: " + f.how_found))
        for ch in f.changes:
            print(wrap(f"Changed in {ch.doc} {ch.ref}:"))
            print(wrap(f"before: {ch.before}", "        "))
            print(wrap(f"after:  {ch.after}", "        "))
        print(wrap("Why it holds up better: " + f.why_stronger))
        print()

    if c.answer:
        a = c.answer
        print("LIVE RE-ANSWER (TRL question)")
        print(wrap(f"v1 [{a.quality_before}]: {a.answer_before}"))
        print(wrap(f"-> {a.note_before}", "        "))
        print(wrap(f"v2 [{a.quality_after}]: {a.answer_after}"))
        print(wrap(f"-> {a.note_after}", "        "))

    ok = all(f.resolved for f in c.flaws) and len(c.flaws) == 5 and c.score_after > c.score_before
    print(f"\nGATE: {len(c.flaws)} flaws, {sum(f.resolved for f in c.flaws)} resolved, "
          f"score {'rises' if c.score_after > c.score_before else 'DOES NOT rise'} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "eu_climate_fund"))
