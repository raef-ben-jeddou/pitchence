"""Generate the TerraVolt data room (v1 with 5 planted flaws, v2 corrected).

Run:  python data/generate_dataroom.py
Writes data/v1/ and data/v2/. All content is fictional.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent
NAVY = HexColor("#13213C")
TEAL = HexColor("#1D786F")

# ---------------------------------------------------------------------------
# Planted-flaw text (single source of truth, reused by checks and tests)
# ---------------------------------------------------------------------------
PERF_CLAIM = {
    "v1": "Our tandem modules deliver 30% more power from the same roof.",
    "v2": "Our tandem cells delivered 18% more power than reference silicon cells "
          "in laboratory tests (see Technical Report, Table 2).",
}
TRL_CLAIM = {
    "v1": "TRL 7, ready for industrial deployment.",
    "v2": "TRL 5 lab-validated; next milestone: 6-month industrial pilot "
          "with 2 prospective customers.",
}
REVENUE_2025 = {"v1": "€120k", "v2": "€80k"}
RAISE = "€800k"
FIN_REVENUE_ROW = 12          # financials row 12 = total revenue
FIN_REVENUE_2025 = 80000
USE_OF_FUNDS = {
    "v1": [("R&D and lab equipment", 200000, ""),
           ("Pilot installation", 150000, ""),
           ("Team (hiring)", 150000, ""),
           ("Operations", 50000, "")],                       # sums to 550k
    "v2": [("R&D: stability and encapsulation", 230000, "M1: 1,000 h damp-heat pass (month 6)"),
           ("Industrial pilot (2 sites)", 250000, "M2: 6-month pilot data from 2 customers (month 12)"),
           ("Team: 4 engineering hires in Sousse", 200000, "M1 + M2 delivery"),
           ("IEC 61215 pre-certification", 80000, "M3: pre-certification report (month 15)"),
           ("Operations", 40000, "Runway to month 18")],        # sums to 800k
}

# ---------------------------------------------------------------------------
# Deck content (page index is 1-based and fixed)
# ---------------------------------------------------------------------------

def deck_pages(v: str) -> list[tuple[str, list[str]]]:
    return [
        ("TerraVolt", [
            "Perovskite-silicon tandem solar modules for industrial rooftops.",
            "Sousse, Tunisia. Pre-seed / seed round, 2026.",
            "Fictional company created for the Pitchence demo.",
        ]),
        ("The problem", [
            "Industrial sites in Tunisia and North Africa face rising electricity costs.",
            "Factory rooftops are limited in size, so standard silicon panels cap on-site generation.",
            "Manufacturers need more power per square metre to cut grid dependence.",
        ]),
        ("Our solution", [
            PERF_CLAIM[v],
            "A perovskite top cell stacked on a silicon bottom cell captures more of the solar spectrum.",
            "Designed for flat industrial roofs in hot, high-irradiance climates.",
        ]),
        ("Technology", [
            "Technology readiness: " + TRL_CLAIM[v],
            "Proprietary encapsulation process for heat and humidity (patent application filed, 2025).",
            "Partnership with a university materials lab in Monastir.",
        ]),
        ("Traction", [
            "2 letters of intent from industrial sites in Sousse and Sfax.",
            "Paid feasibility studies delivered to 3 manufacturers.",
            "Selected for a regional cleantech accelerator (2025).",
        ]),
        ("Financial highlights", [
            f"Revenue 2025: {REVENUE_2025[v]} (feasibility studies and engineering services).",
            "Gross margin on services: 55%.",
            "Module sales planned from 2027 after pilot validation.",
        ]),
        ("Market", [
            "Target: industrial rooftops in Tunisia, Morocco and Egypt.",
            "Serviceable market estimated at 1.2 GW of industrial rooftop capacity by 2030.",
            "Initial segment: textile, food processing and automotive component plants.",
        ]),
        ("Business model", [
            "Module sales to EPC installers and direct industrial customers.",
            "Recurring operations and maintenance contracts.",
            "Engineering services fund early operations.",
        ]),
        ("Team", [
            "CEO: PhD in materials science, 8 years in photovoltaic research.",
            "CTO: former process engineer at a European solar cell manufacturer.",
            "COO: 10 years in industrial operations in Tunisia.",
            "Local impact: 12 engineering and assembly jobs in Sousse by 2027, sourcing glass and frames from Tunisian suppliers.",
        ]),
        ("The ask", [
            f"We are raising {RAISE} in a pre-seed / seed round.",
            ("Use of funds: R&D, industrial pilot, team and certification, each tied to a milestone."
             if v == "v2" else "Use of funds: R&D, pilot, team and operations."),
            "Contact: founders@terravolt.example",
        ]),
    ]


TECH_PAGES = [
    ("Technical Report: TerraVolt tandem cells", [
        "Scope: laboratory characterisation of perovskite-silicon tandem cells.",
        "Prepared by the TerraVolt R&D team with the university materials lab in Monastir.",
        "Report date: October 2025.",
    ]),
    ("Test conditions and readiness", [
        "All results were obtained on laboratory-scale cells of 1 cm2 under standard test conditions (STC).",
        "No outdoor or field testing has been performed to date.",
        "Current readiness: laboratory validation (TRL 4 to 5).",
        "No module-scale prototype has been tested.",
    ]),
    ("Results", [
        "Table 2: Relative power gain versus reference silicon cell: 18%.",
        "Tandem cell efficiency (best cell): 27.1%. Reference silicon cell: 23.0%.",
        "Measurements repeated on 12 cells; mean relative gain 17.6%.",
    ]),
    ("Stability and next steps", [
        "Damp-heat stability: 500 hours completed; 1,000 hours planned.",
        "Next step: module-scale prototype and outdoor pilot testing.",
        "Certification work (IEC 61215) has not started.",
    ]),
]


def _write_pdf(path: Path, pages: list[tuple[str, list[str]]], deck: bool) -> None:
    size = landscape(A4) if deck else A4
    w, h = size
    c = canvas.Canvas(str(path), pagesize=size)
    for i, (title, lines) in enumerate(pages, start=1):
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 26 if deck else 18)
        c.drawString(60, h - 80, title)
        c.setFillColor(TEAL)
        c.rect(60, h - 95, 80, 4, stroke=0, fill=1)
        c.setFillColor(NAVY)
        c.setFont("Helvetica", 15 if deck else 12)
        y = h - 140
        for line in lines:
            for wrapped in simpleSplit(line, "Helvetica", 15 if deck else 12, w - 140):
                c.drawString(70, y, wrapped)
                y -= 24 if deck else 18
            y -= 8
        c.setFont("Helvetica", 9)
        c.drawString(60, 30, f"TerraVolt (fictional)  |  page {i}")
        c.showPage()
    c.save()


def _write_financials(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "P&L"
    rows = [
        ["Line", 2024, 2025, 2026, 2027],                       # 1
        ["Company: TerraVolt SARL (fictional)", None, None, None, None],  # 2
        ["Currency: EUR", None, None, None, None],              # 3
        [None] * 5,                                              # 4
        ["REVENUE", None, None, None, None],                    # 5
        ["Feasibility studies", 15000, 50000, 60000, 60000],    # 6
        ["Engineering services", 5000, 30000, 40000, 50000],    # 7
        ["Pilot fees", 0, 0, 90000, 0],                         # 8
        ["Module sales", 0, 0, 0, 600000],                      # 9
        ["O&M contracts", 0, 0, 0, 40000],                      # 10
        ["Other", 0, 0, 0, 0],                                  # 11
        ["Total revenue", 20000, FIN_REVENUE_2025, 190000, 750000],  # 12
        [None] * 5,                                              # 13
        ["COSTS", None, None, None, None],                      # 14
        ["Cost of sales", 9000, 36000, 120000, 450000],         # 15
        ["Salaries", 60000, 140000, 380000, 520000],            # 16
        ["R&D materials", 25000, 60000, 150000, 120000],        # 17
        ["Other operating costs", 10000, 25000, 60000, 90000],  # 18
        ["Total costs", 104000, 261000, 710000, 1180000],       # 19
        ["EBITDA", -84000, -181000, -520000, -430000],          # 20
        [None] * 5,                                              # 21
        ["Headcount (end of year)", 3, 5, 10, 15],              # 22
    ]
    for r in rows:
        ws.append(r)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.cell(row=FIN_REVENUE_ROW, column=1).font = Font(bold=True)
    assert ws.cell(row=FIN_REVENUE_ROW, column=1).value == "Total revenue"
    ws.column_dimensions["A"].width = 36
    wb.save(path)


def _write_use_of_funds(path: Path, v: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Use of funds"
    ws.append(["Category", "Amount (EUR)", "Milestone"])
    for cat, amt, ms in USE_OF_FUNDS[v]:
        ws.append([cat, amt, ms or None])
    ws.append(["Total", sum(a for _, a, _ in USE_OF_FUNDS[v]), None])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["C"].width = 55
    wb.save(path)


def _write_cap_table(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Cap table"
    ws.append(["Shareholder", "Shares", "Ownership"])
    for row in [("CEO (founder)", 4000, "40%"), ("CTO (founder)", 3000, "30%"),
                ("COO (founder)", 2000, "20%"), ("ESOP pool", 1000, "10%")]:
        ws.append(list(row))
    ws.append(["Total", 10000, "100%"])
    wb.save(path)


def generate(v: str) -> Path:
    out = HERE / v
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    _write_pdf(out / f"deck_{v}.pdf", deck_pages(v), deck=True)
    _write_pdf(out / f"tech_report_{v}.pdf", TECH_PAGES, deck=False)
    _write_financials(out / f"financials_{v}.xlsx")
    _write_use_of_funds(out / f"use_of_funds_{v}.xlsx", v)
    if v == "v2":
        _write_cap_table(out / "cap_table_v2.xlsx")
    return out


if __name__ == "__main__":
    for version in ("v1", "v2"):
        print("wrote", generate(version))
