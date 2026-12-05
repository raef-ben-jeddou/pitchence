"""Record every LLM response the demo needs, then prove the demo replays offline.

    python scripts/warm_cache.py           # fill missing responses (live calls only on a miss), then replay-check
    python scripts/warm_cache.py --check   # replay-check only: no network, no API key needed

Runs all 2 data rooms x 3 investors through the same pipeline the app uses
(Analyst -> Associate with the demo answers -> Partner) and the before/after
comparison. The replay check runs with PITCHENCE_REPLAY=1, so any response
missing from cache/llm fails loudly here instead of during the demo.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pitchence.compare import compare  # noqa: E402
from pitchence.investors import INVESTOR_IDS  # noqa: E402
from pitchence.llm import CACHE_DIR, LLMError  # noqa: E402
from pitchence.pipeline import RunResult, run_full  # noqa: E402

VERSIONS = ("v1", "v2")


def run_all(label: str) -> dict[tuple[str, str], RunResult]:
    runs = {}
    for inv in INVESTOR_IDS:
        for v in VERSIONS:
            r = run_full(v, inv)
            runs[(v, inv)] = r
            p = r.partner
            print(f"  [{label}] {v} {inv:16s} findings={len(r.analyst.findings)} "
                  f"turns={sum(t.role == 'founder' for t in r.transcript)} "
                  f"score={p.score:5.1f} {p.verdict}")
        c = compare(runs[("v1", inv)], runs[("v2", inv)])
        resolved = sum(f.resolved for f in c.flaws)
        print(f"  [{label}] compare {inv:16s} {c.score_before:g} -> {c.score_after:g}, "
              f"{resolved}/{len(c.flaws)} flaws resolved")
    return runs


def signature(runs) -> dict:
    return {k: (r.partner.score, r.partner.verdict, len(r.analyst.findings), len(r.transcript))
            for k, r in runs.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="replay-check only (offline)")
    args = ap.parse_args()

    before = len(list(CACHE_DIR.glob("*.json")))
    warm = None
    if not args.check:
        print("Warming cache (live call only where a response is missing)…")
        warm = run_all("warm")
        print(f"  cache files: {before} -> {len(list(CACHE_DIR.glob('*.json')))}")

        from pitchence import voice  # download the speech model now, not on stage
        print(f"  voice input: {'ready' if voice.available() else 'unavailable (text input only)'}")

    print("Replay check (PITCHENCE_REPLAY=1, no network)…")
    os.environ["PITCHENCE_REPLAY"] = "1"
    os.environ.pop("ANTHROPIC_API_KEY", None)  # prove no call can reach the API
    try:
        replay = run_all("replay")
    except LLMError as e:
        print(f"FAIL: {e}")
        return 1
    if warm is not None and signature(warm) != signature(replay):
        print("FAIL: replayed results differ from the warmed run")
        return 1
    print("PASS: all 6 runs and 3 comparisons replay from cache")
    return 0


if __name__ == "__main__":
    sys.exit(main())
