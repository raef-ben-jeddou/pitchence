"""Deterministic Python cross-checks (flaws 3, 4, 5).

Numbers from the deck come in as LLM-extracted `Claim`s (each with a verbatim
quote, so grounding still applies). Numbers from spreadsheets are read directly.
"""
from __future__ import annotations

import re
from pathlib import Path

from .models import Claim, Evidence, Finding, FlawId
from .parsing import xlsx_rows

# Required document types -> filename keywords
REQUIRED_DOCS: dict[str, tuple[str, ...]] = {
    "pitch_deck": ("deck",),
    "financials": ("financial",),
    "technical_report": ("tech",),
    "use_of_funds": ("use_of_funds", "use-of-funds", "funds"),
    "cap_table": ("cap_table", "cap-table", "captable"),
}
DOC_LABELS = {
    "pitch_deck": "pitch deck", "financials": "financial model",
    "technical_report": "technical report", "use_of_funds": "use-of-funds table",
    "cap_table": "cap table",
}
TOLERANCE = 0.01  # numbers within 1% count as consistent


def doc_present(doc_type: str, files: list[str]) -> bool:
    return any(kw in f.lower() for kw in REQUIRED_DOCS[doc_type] for f in files)


def find_file(doc_type: str, files: list[str]) -> str | None:
    return next((f for f in files if any(kw in f.lower() for kw in REQUIRED_DOCS[doc_type])), None)


def parse_money(text: str) -> float | None:
    """'€120k' -> 120000, '€1.2M' -> 1200000, '80,000' -> 80000, '550k EUR' -> 550000."""
    t = text.lower().replace(" ", " ")
    num_re = r"(\d[\d,]*(?:\.\d+)?)\s*(k|m|mn|million|thousand)?\b"
    # prefer a currency-anchored number so "Revenue 2025: €120k" yields 120k, not 2025
    m = (re.search(r"[€$£]\s*" + num_re, t)
         or re.search(num_re + r"\s*(?:eur|euros?|tnd|usd)\b", t)
         or re.search(num_re, t))
    if not m:
        return None
    num = float(re.sub(r"[,\s]", "", m.group(1)))
    mult = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6}.get(m.group(2) or "", 1)
    return num * mult


def _differs(a: float, b: float) -> bool:
    return abs(a - b) > TOLERANCE * max(abs(a), abs(b), 1)


def _fmt_eur(x: float) -> str:
    return f"€{x / 1000:,.0f}k" if x < 1e6 else f"€{x / 1e6:,.2f}M"


def _row_text(row: tuple) -> str:
    out = []
    for v in row:
        if v is None or str(v).strip() == "":
            continue
        out.append(str(int(v)) if isinstance(v, float) and v.is_integer() else str(v))
    return " | ".join(out)


# ---------------------------------------------------------------------------
# Spreadsheet readers
# ---------------------------------------------------------------------------

def financials_revenue(path: Path) -> dict[int, tuple[float, int, str, str]]:
    """{year: (value, row_number, sheet_ref, row_text)} for the 'Total revenue' row."""
    rows = xlsx_rows(path)
    if not rows:
        return {}
    header = rows[0][1]
    years = {i: int(v) for i, v in enumerate(header) if isinstance(v, (int, float)) and 1990 < v < 2100}
    from openpyxl import load_workbook
    sheet = load_workbook(path, read_only=True).worksheets[0].title
    for r, row in rows:
        if row and isinstance(row[0], str) and row[0].strip().lower() == "total revenue":
            return {y: (float(row[i]), r, f"{sheet}!R{r}", _row_text(row))
                    for i, y in years.items() if isinstance(row[i], (int, float))}
    return {}


def use_of_funds_total(path: Path) -> tuple[float, str, str, bool]:
    """(sum of line items, ref, quote, all_lines_have_milestone)."""
    from openpyxl import load_workbook
    sheet = load_workbook(path, read_only=True).worksheets[0].title
    rows = xlsx_rows(path)
    total, total_ref, total_quote, milestones = 0.0, None, None, True
    for r, row in rows[1:]:
        if not row or row[0] is None:
            continue
        label = str(row[0]).strip()
        if label.lower().startswith("total"):
            total_ref, total_quote = f"{sheet}!R{r}", _row_text(row)
            continue
        if len(row) > 1 and isinstance(row[1], (int, float)):
            total += float(row[1])
            if len(row) < 3 or not row[2]:
                milestones = False
    if total_ref is None:  # no total row: cite the last line item instead
        last_r, last_row = rows[-1]
        total_ref, total_quote = f"{sheet}!R{last_r}", _row_text(last_row)
    return total, total_ref, total_quote, milestones


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------

def check_revenue(claims: list[Claim], folder: Path, files: list[str]) -> list[Finding]:
    fin = find_file("financials", files)
    if not fin:
        return []
    revenue = financials_revenue(Path(folder) / fin)
    out = []
    for c in claims:
        if c.metric != "revenue" or c.year not in revenue:
            continue
        deck_val = parse_money(c.value)
        fin_val, _, ref, row_quote = revenue[c.year]
        if deck_val is None or not _differs(deck_val, fin_val):
            continue
        out.append(Finding(
            flaw_id=FlawId.REVENUE_MISMATCH, severity="high",
            title=f"Revenue {c.year} differs between deck and financial model",
            why_it_matters=(f"The deck reports {_fmt_eur(deck_val)} but the financial model shows "
                            f"{_fmt_eur(fin_val)} for {c.year}. Inconsistent numbers undermine trust "
                            "in every other figure."),
            required_action="Reconcile the revenue figure so the deck and the financial model match.",
            evidence=[Evidence(doc=c.doc, ref=c.ref, quote=c.quote),
                      Evidence(doc=fin, ref=ref, quote=row_quote)],
        ))
    return out


def check_raise_vs_use_of_funds(claims: list[Claim], folder: Path, files: list[str]) -> list[Finding]:
    uof = find_file("use_of_funds", files)
    raise_claim = next((c for c in claims if c.metric == "raise_amount"), None)
    if not uof or not raise_claim:
        return []
    asked = parse_money(raise_claim.value)
    total, ref, quote, _ = use_of_funds_total(Path(folder) / uof)
    if not total:  # no amounts read: the layout isn't the expected one, so this can't be checked
        return []
    if asked is None or not _differs(asked, total):
        return []
    gap = asked - total
    return [Finding(
        flaw_id=FlawId.RAISE_VS_USE_OF_FUNDS, severity="high",
        title="Requested amount does not match the use of funds",
        why_it_matters=(f"The deck asks for {_fmt_eur(asked)} but the use-of-funds table only allocates "
                        f"{_fmt_eur(total)} ({_fmt_eur(abs(gap))} "
                        f"{'unexplained' if gap > 0 else 'over-allocated'}). Investors need to see what "
                        "every euro finances."),
        required_action="Make the use-of-funds table add up to the raise and tie each line to a milestone.",
        evidence=[Evidence(doc=raise_claim.doc, ref=raise_claim.ref, quote=raise_claim.quote),
                  Evidence(doc=uof, ref=ref, quote=quote)],
    )]


def check_required_docs(files: list[str]) -> list[Finding]:
    out = []
    for doc_type in REQUIRED_DOCS:
        if not doc_present(doc_type, files):
            label = DOC_LABELS[doc_type]
            out.append(Finding(
                flaw_id=FlawId.MISSING_DOCUMENT, severity="medium", missing_doc=doc_type,
                title=f"Missing document: {label}",
                why_it_matters=(f"No {label} was found in the data room. Investors cannot complete due "
                                "diligence without it."),
                required_action=f"Add the {label} to the data room.",
                evidence=[Evidence(doc="data room", ref="file list",
                                   quote="Files present: " + ", ".join(files))],
            ))
    return out


def run_rules(claims: list[Claim], folder: Path, files: list[str]) -> list[Finding]:
    out = []
    for check in (check_revenue, check_raise_vs_use_of_funds):
        try:
            out += check(claims, folder, files)
        except (ValueError, IndexError, TypeError, KeyError, OSError):
            # a founder's spreadsheet in another layout: skip the check rather than fail the room
            # (uploads.unreadable_checks tells the founder which checks didn't run)
            pass
    return out + check_required_docs(files)
