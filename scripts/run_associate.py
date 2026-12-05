"""Step 3 gate: run the Associate for one data room + investor with canned answers.

    python scripts/run_associate.py [v1|v2] [investor_id] [n_answers]
"""
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pitchence.analyst import run_analyst  # noqa: E402
from pitchence.pipeline import dataroom_folder, run_interview  # noqa: E402


def run(version: str, investor_id: str, n_answers: int = 4, use_cache: bool = True):
    analyst = run_analyst(dataroom_folder(version), use_cache)
    return run_interview(version, investor_id, analyst, max_answers=n_answers, use_cache=use_cache)


if __name__ == "__main__":
    v = sys.argv[1] if len(sys.argv) > 1 else "v1"
    inv = sys.argv[2] if len(sys.argv) > 2 else "eu_climate_fund"
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    for t in run(v, inv, n):
        tag = f"ASSOCIATE [{t.topic}]" if t.role == "associate" else f"FOUNDER   [{t.quality}]"
        print(textwrap.fill(f"{tag}: {t.text}", 110, subsequent_indent="    "))
        if t.note:
            print(textwrap.fill(f"   -> {t.note}", 110, subsequent_indent="      "))
        print()
