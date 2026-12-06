"""Generate a second test data room, for trying the upload flow: Saqiya (fictional).

Saqiya: soil-moisture sensors and an irrigation advice app for olive and citrus farms,
Kairouan, Tunisia. Two versions, like TerraVolt:

  before/  5 planted problems an investor would catch
           1. performance: deck says 40% less water, the field trial measured 22%
           2. readiness:   deck says TRL 8, deployed on 1,200 farms; the trial covers 14 farms (TRL 6)
           3. revenue:     deck says €210k for 2025, the financial model says €140k
           4. raise:       deck asks for €600k, the use of funds adds up to €450k, no milestones
           5. cap table:   missing
  after/   the same startup with all 5 fixed

Run:  python data/generate_sample_dataroom.py [output folder]
File names are the ones a founder would use; the upload page guesses each file's type from them.
All content is fictional.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

NAVY = HexColor("#13213C")
GREEN = HexColor("#3A7D44")
NAME = "Saqiya"

PERF_CLAIM = {
    "before": "Farmers using Saqiya cut irrigation water by 40% while keeping their yields.",
    "after": "In a one-season field trial on 14 farms, Saqiya plots used 22% less irrigation water "
             "than neighbouring control plots, with no yield loss (Field Trial Report, Table 3).",
}
TRL_CLAIM = {
    "before": "TRL 8: deployed at scale on 1,200 farms across central Tunisia.",
    "after": "TRL 6: validated in a 14-farm field trial in Kairouan; next milestone: "
             "150 paying farms over the 2027 season.",
}
REVENUE_2025 = {"before": "€210k", "after": "€140k"}
FIN_REVENUE_2025 = 140000
RAISE = "€600k"
USE_OF_FUNDS = {
    "before": [("Sensor manufacturing", 180000, ""),
               ("Software development", 120000, ""),
               ("Sales and marketing", 100000, ""),
               ("Operations", 50000, "")],                                   # sums to 450k
    "after": [("Sensor manufacturing: 2,000 units", 200000, "M1: 150 farms equipped (month 8)"),
              ("Agronomy app: Arabic voice advice", 130000, "M2: app in Arabic and French (month 6)"),
              ("Field sales team: 3 agronomists in Kairouan and Sidi Bouzid", 160000,
               "M3: 150 paying farms, 85% renewal (month 14)"),
              ("Second-season trial with the regional agriculture office", 60000,
               "M4: independent water-savings report (month 12)"),
              ("Operations", 50000, "Runway to month 18")],                  # sums to 600k
}


def deck_pages(v: str) -> list[tuple[str, list[str]]]:
    return [
        (NAME, [
            "Soil-moisture sensors and irrigation advice for olive and citrus farms.",
            "Kairouan, Tunisia. Seed round, 2026.",
            "Fictional company created to test Pitchence.",
        ]),
        ("The problem", [
            "Central Tunisia has had six drought years in eight; groundwater levels keep falling.",
            "Most farmers irrigate by habit, not by need: up to half the water never reaches the roots.",
            "Water quotas are tightening, and the cost of pumping keeps rising.",
        ]),
        ("Our solution", [
            PERF_CLAIM[v],
            "Solar-powered sensors measure soil moisture at two depths, every hour.",
            "The app tells the farmer when and how long to irrigate, by SMS or voice message in Arabic.",
        ]),
        ("Technology", [
            "Technology readiness: " + TRL_CLAIM[v],
            "Sensor designed in-house, assembled in Sousse; LoRa network, 3 km range.",
            "Irrigation model built with the Institut de l'Olivier research station.",
        ]),
        ("Traction", [
            "14 farms in the 2025 trial season; 11 asked to continue in 2026.",
            "Letter of intent from an olive oil exporter for 60 supplier farms.",
            "Winner of a regional agritech challenge (2025).",
        ]),
        ("Financial highlights", [
            f"Revenue 2025: {REVENUE_2025[v]} (sensor kits, subscriptions and a water-audit contract).",
            "Subscription: €12 per hectare per month during the irrigation season.",
            "Gross margin on subscriptions: 68%.",
        ]),
        ("Market", [
            "1.8 million hectares of olive groves in Tunisia; 400,000 ha irrigated.",
            "Initial segment: irrigated olive and citrus farms of 5 to 50 ha in Kairouan and Sidi Bouzid.",
            "Next: Morocco and Egypt, which face the same water stress.",
        ]),
        ("Business model", [
            "Sensor kit sold at cost; revenue from seasonal subscriptions.",
            "Water audits for exporters who must prove sustainable sourcing.",
            "Partnerships with agricultural input dealers for distribution.",
        ]),
        ("Team", [
            "CEO: agronomist, 9 years with irrigation projects in central Tunisia.",
            "CTO: embedded systems engineer, formerly at an IoT start-up in Tunis.",
            "Head of sales: grew up on an olive farm in Kairouan; 6 years in agricultural supplies.",
        ]),
        ("The ask", [
            f"We are raising {RAISE} in a seed round.",
            ("Use of funds: manufacturing, app, field sales and a second trial, each tied to a milestone."
             if v == "after" else "Use of funds: manufacturing, software, sales and operations."),
            "Contact: founders@saqiya.example",
        ]),
    ]


TRIAL_PAGES = [
    ("Field Trial Report: Saqiya irrigation advice", [
        "Scope: one irrigation season (April to October 2025) on 14 olive and citrus farms in Kairouan.",
        "Prepared by the Saqiya team with the agronomy department of a regional research station.",
        "Report date: November 2025.",
    ]),
    ("Trial design and readiness", [
        "Each farm kept a control plot irrigated as usual next to a Saqiya plot of the same crop and soil.",
        "Water use measured with flow meters on both plots; yields weighed at harvest.",
        "Scale: 14 farms, 61 sensors, one season. No deployment beyond the trial farms to date.",
        "Current readiness: system validated in the field on trial farms (TRL 6).",
    ]),
    ("Results", [
        "Table 3: Irrigation water used, Saqiya plots versus control plots: 22% less (mean of 14 farms).",
        "Range across farms: 9% to 31% less water.",
        "Yield difference: within 3%, not statistically significant.",
    ]),
    ("Limits and next steps", [
        "One season only: results in a wetter or drier year may differ.",
        "Sensor failure rate: 4 of 61 sensors (7%) needed replacement during the season.",
        "Next step: second-season trial with more farms and an independent water-savings audit.",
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
        c.setFillColor(GREEN)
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
        c.drawString(60, 30, f"{NAME} (fictional)  |  page {i}")
        c.showPage()
    c.save()


def _write_financials(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "P&L"
    rows = [
        ["Line", 2024, 2025, 2026, 2027],
        [f"Company: {NAME} SARL (fictional)", None, None, None, None],
        ["Currency: EUR", None, None, None, None],
        [None] * 5,
        ["REVENUE", None, None, None, None],
        ["Sensor kits", 6000, 42000, 90000, 160000],
        ["Subscriptions", 4000, 63000, 210000, 520000],
        ["Water audits for exporters", 0, 35000, 60000, 120000],
        ["Total revenue", 10000, FIN_REVENUE_2025, 360000, 800000],
        [None] * 5,
        ["COSTS", None, None, None, None],
        ["Cost of sales", 7000, 52000, 120000, 250000],
        ["Salaries", 48000, 110000, 300000, 420000],
        ["R&D and trials", 20000, 45000, 90000, 80000],
        ["Other operating costs", 8000, 22000, 50000, 70000],
        ["Total costs", 83000, 229000, 560000, 820000],
        ["EBITDA", -73000, -89000, -200000, -20000],
        [None] * 5,
        ["Farms under subscription (end of year)", 0, 14, 150, 420],
        ["Headcount (end of year)", 3, 6, 12, 16],
    ]
    for r in rows:
        ws.append(r)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.column_dimensions["A"].width = 40
    wb.save(path)


def _write_use_of_funds(path: Path, v: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Use of funds"
    ws.append(["Use", "Amount (EUR)", "Milestone"])
    for label, amount, milestone in USE_OF_FUNDS[v]:
        ws.append([label, amount, milestone or None])
    ws.append(["Total", sum(a for _, a, _ in USE_OF_FUNDS[v]), None])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.column_dimensions["A"].width = 55
    ws.column_dimensions["C"].width = 50
    wb.save(path)


def _write_cap_table(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Cap table"
    ws.append(["Shareholder", "Shares", "Ownership"])
    for row in [("CEO (founder)", 4500, "45%"), ("CTO (founder)", 3500, "35%"),
                ("Head of sales", 1000, "10%"), ("ESOP pool", 1000, "10%")]:
        ws.append(list(row))
    ws.append(["Total", 10000, "100%"])
    wb.save(path)


def generate(root: Path, v: str) -> Path:
    out = root / ("1 - before fixes" if v == "before" else "2 - after fixes")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    _write_pdf(out / f"{NAME} Pitch Deck.pdf", deck_pages(v), deck=True)
    _write_pdf(out / f"{NAME} Field Trial Report.pdf", TRIAL_PAGES, deck=False)
    _write_financials(out / f"{NAME} Financial Model.xlsx")
    _write_use_of_funds(out / f"{NAME} Use of Funds.xlsx", v)
    if v == "after":
        _write_cap_table(out / f"{NAME} Cap Table.xlsx")
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "sample_saqiya"
    for version in ("before", "after"):
        print("wrote", generate(root, version))
