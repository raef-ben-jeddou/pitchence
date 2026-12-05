"""Step 0 gate: one tiny live call returning validated JSON."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel

from pitchence.llm import MODEL, call_json


class Ping(BaseModel):
    ok: bool
    word: str


if __name__ == "__main__":
    r = call_json("Reply in JSON.", "Return ok=true and word='pitchence'.", Ping,
                  use_cache=False, effort="low", max_tokens=2000)
    print(f"model={MODEL} -> {r}")
    assert r.ok and r.word.lower() == "pitchence"
    print("SMOKE OK")
