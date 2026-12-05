"""A founder's own data room: save uploaded files under names the Analyst recognises.

The Analyst finds each document type by a keyword in its file name (rules.REQUIRED_DOCS).
Rather than ask founders to rename their files, the app asks what each file is and saves it
under a canonical name (pitch_deck.pdf, financials.xlsx...). Quotes then cite those names.
"""
from __future__ import annotations

import re
from pathlib import Path

from .parsing import SUPPORTED
from .rules import financials_revenue, find_file, use_of_funds_total

# type -> (label shown to the founder, allowed extensions, canonical stem)
DOC_TYPES: dict[str, tuple[str, set[str], str]] = {
    "pitch_deck": ("Pitch deck", {".pdf"}, "pitch_deck"),
    "financials": ("Financial model", {".xlsx"}, "financials"),
    "technical_report": ("Technical report or test results", {".pdf"}, "technical_report"),
    "use_of_funds": ("Use of funds", {".xlsx"}, "use_of_funds"),
    "cap_table": ("Cap table", {".pdf", ".xlsx"}, "cap_table"),
    "other": ("Other supporting document", {".pdf", ".xlsx"}, "supporting"),
}
MAX_FILES, MAX_BYTES = 10, 15 * 1024 * 1024

_GUESS = [  # first match wins: specific words before general ones
    ("cap_table", r"cap.?table|shareholder|ownership"),
    ("use_of_funds", r"use.?of.?funds|funds|budget|allocation"),
    ("financials", r"financ|p&l|forecast|model|revenue|business.?plan"),
    ("pitch_deck", r"deck|pitch|presentation|slides"),
    ("technical_report", r"tech|test|lab|trl|report|validation|whitepaper"),
]


def guess_doc_type(filename: str) -> str:
    """Pre-fill the dropdown from the file name; the founder can change it."""
    name = filename.lower()
    ext = Path(name).suffix
    for doc_type, pattern in _GUESS:
        if re.search(pattern, name) and ext in DOC_TYPES[doc_type][1]:
            return doc_type
    return "pitch_deck" if ext == ".pdf" else "financials"


def problems(files: list[tuple[str, int, str]]) -> list[str]:
    """Reasons the upload can't run yet. files: (name, size in bytes, chosen type)."""
    out = []
    if not files:
        return ["Upload at least your pitch deck."]
    if len(files) > MAX_FILES:
        out.append(f"Upload at most {MAX_FILES} files.")
    for name, size, doc_type in files:
        ext = Path(name).suffix.lower()
        label, allowed, _ = DOC_TYPES[doc_type]
        if ext not in SUPPORTED:
            out.append(f"{name}: only PDF and Excel (.xlsx) files can be read.")
        elif ext not in allowed:
            out.append(f"{name}: a {label.lower()} must be " + " or ".join(sorted(allowed)) + ".")
        if size > MAX_BYTES:
            out.append(f"{name}: larger than {MAX_BYTES // (1024 * 1024)} MB.")
    counts = {t: sum(1 for *_, d in files if d == t) for t in DOC_TYPES}
    if counts["pitch_deck"] != 1:
        out.append("Mark exactly one file as the pitch deck.")
    for t in ("financials", "use_of_funds", "cap_table"):
        if counts[t] > 1:
            out.append(f"Mark only one file as the {DOC_TYPES[t][0].lower()}.")
    return out


def save_dataroom(files: list[tuple[str, bytes, str]], dest: Path) -> list[str]:
    """Write (original name, content, type) under canonical names; returns the saved names."""
    dest.mkdir(parents=True, exist_ok=True)
    for old in dest.iterdir():
        old.unlink()
    seen: dict[str, int] = {}
    saved = []
    for name, data, doc_type in files:
        stem = DOC_TYPES[doc_type][2]
        seen[stem] = seen.get(stem, 0) + 1
        suffix = f"_{seen[stem]}" if seen[stem] > 1 or doc_type in ("technical_report", "other") else ""
        new = f"{stem}{suffix}{Path(name).suffix.lower()}"
        (dest / new).write_bytes(data)
        saved.append(new)
    return saved


def unreadable_checks(folder: Path, files: list[str]) -> list[str]:
    """Number checks that couldn't run because a spreadsheet isn't in the expected layout,
    so the founder knows a missing red flag may mean 'not checked', not 'all good'."""
    def fails(read, path: Path) -> bool:
        try:
            return not read(path)
        except (ValueError, IndexError, TypeError, KeyError, OSError):
            return True

    out = []
    fin = find_file("financials", files)
    if fin and fails(financials_revenue, folder / fin):
        out.append("Revenue in the deck vs the financial model: the model's first sheet needs a row "
                   "labelled “Total revenue”, with the years (e.g. 2025) in the header row.")
    uof = find_file("use_of_funds", files)
    if uof and fails(lambda p: use_of_funds_total(p)[0], folder / uof):
        out.append("Amount raised vs use of funds: the first sheet needs one line per use, with the "
                   "label in column A and the amount in column B (milestone in column C).")
    return out
