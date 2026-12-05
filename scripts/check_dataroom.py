"""Step 1 gate: read the generated data rooms back and assert the planted flaws."""
import sys
from pathlib import Path

import fitz  # PyMuPDF
from openpyxl import load_workbook

DATA = Path(__file__).resolve().parent.parent / "data"


def page_text(pdf: Path, page: int) -> str:
    with fitz.open(pdf) as doc:
        return doc[page - 1].get_text()


def uof_sum(xlsx: Path) -> int:
    ws = load_workbook(xlsx, data_only=True).active
    return sum(r[1] for r in ws.iter_rows(min_row=2, values_only=True)
               if r[0] and not str(r[0]).startswith("Total"))


def main() -> int:
    v1, v2 = DATA / "v1", DATA / "v2"
    checks = [
        ("deck p.4 v1 says TRL 7", "TRL 7" in page_text(v1 / "deck_v1.pdf", 4)),
        ("deck p.4 v2 says TRL 5", "TRL 5" in page_text(v2 / "deck_v2.pdf", 4)),
        ("deck p.3 v1 says 30%", "30%" in page_text(v1 / "deck_v1.pdf", 3)),
        ("deck p.3 v2 says 18%", "18%" in page_text(v2 / "deck_v2.pdf", 3)),
        ("tech p.2 says lab only", "No outdoor or field testing" in page_text(v1 / "tech_report_v1.pdf", 2)),
        ("tech p.3 shows 18%", "18%" in page_text(v1 / "tech_report_v1.pdf", 3)),
        ("deck p.6 v1 says €120k", "€120k" in page_text(v1 / "deck_v1.pdf", 6)),
        ("deck p.6 v2 says €80k", "€80k" in page_text(v2 / "deck_v2.pdf", 6)),
        ("deck p.10 says €800k", "€800k" in page_text(v1 / "deck_v1.pdf", 10)),
        ("financials row 12 2025 = 80000",
         load_workbook(v1 / "financials_v1.xlsx", data_only=True).active.cell(12, 3).value == 80000),
        ("use of funds v1 sums 550k", uof_sum(v1 / "use_of_funds_v1.xlsx") == 550000),
        ("use of funds v2 sums 800k", uof_sum(v2 / "use_of_funds_v2.xlsx") == 800000),
        ("no cap table in v1", not list(v1.glob("cap_table*"))),
        ("cap table in v2", (v2 / "cap_table_v2.xlsx").exists()),
        ("deck has 10 pages", fitz.open(v1 / "deck_v1.pdf").page_count == 10),
    ]
    failed = 0
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
        failed += not ok
    print(f"\n{len(checks) - failed}/{len(checks)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
