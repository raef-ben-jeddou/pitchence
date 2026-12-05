import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "data"))

import generate_dataroom  # noqa: E402

for _v in ("v1", "v2"):
    if not (ROOT / "data" / _v).exists():
        generate_dataroom.generate(_v)
