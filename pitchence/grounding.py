"""Grounding validator: no source, no warning.

A finding survives only if every quote it cites appears in the parsed text of
the cited doc and ref. Missing-document findings are grounded against the file
list instead (there is nothing to quote).
"""
from __future__ import annotations

import re
import unicodedata

from .models import Chunk, Finding, FlawId

_QUOTE_MAP = str.maketrans({
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "−": "-", " ": " ",
})
_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…)\s*")
MIN_FRAGMENT = 8  # an ellipsis fragment shorter than this proves nothing


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)  # also expands ligatures (ﬁ -> fi)
    text = text.translate(_QUOTE_MAP).lower()
    text = re.sub(r"\s+", " ", text).strip()
    return text.strip(" .;:,\"'")


def normalise_ref(ref: str) -> str:
    """Accept 'p.4', 'page 4', 'p 4', '4' -> 'p.4'; 'P&L!R12' stays as is."""
    ref = ref.strip()
    if "!" in ref:
        sheet, _, cell = ref.partition("!")
        digits = re.sub(r"\D", "", cell)
        return f"{sheet.strip()}!R{digits}" if digits else ref
    m = re.fullmatch(r"(?:p(?:age)?\.?\s*)?(\d+)", ref, flags=re.I)
    return f"p.{m.group(1)}" if m else ref


def quote_in_text(quote: str, text: str) -> bool:
    """Every ellipsis-separated fragment must appear, in order."""
    hay = normalise(text)
    frags = [normalise(f) for f in _ELLIPSIS.split(quote)]
    frags = [f for f in frags if f]
    if not frags or any(len(f) < MIN_FRAGMENT for f in frags) and len(frags) > 1:
        return False
    pos = 0
    for f in frags:
        i = hay.find(f, pos)
        if i < 0:
            return False
        pos = i + len(f)
    return True


def _index(chunks: list[Chunk]) -> dict[tuple[str, str], str]:
    return {(c.doc, c.ref): c.text for c in chunks}


def is_grounded(finding: Finding, chunks: list[Chunk], files: list[str],
                index: dict | None = None) -> tuple[bool, str]:
    if finding.flaw_id == FlawId.MISSING_DOCUMENT:
        # grounded iff the doc type it names really is absent from the data room
        from .rules import doc_present
        if not finding.missing_doc:
            return False, "missing-document finding names no required doc type"
        if doc_present(finding.missing_doc, files):
            return False, "doc is actually present"
        return True, "ok"

    if not finding.evidence:
        return False, "no evidence"
    index = index if index is not None else _index(chunks)
    for ev in finding.evidence:
        text = index.get((ev.doc, normalise_ref(ev.ref)))
        if text is None:
            return False, f"unknown source {ev.doc} {ev.ref}"
        if not quote_in_text(ev.quote, text):
            return False, f"quote not found in {ev.doc} {ev.ref}: {ev.quote[:60]!r}"
    return True, "ok"


def ground(findings: list[Finding], chunks: list[Chunk], files: list[str]
           ) -> tuple[list[Finding], list[tuple[Finding, str]]]:
    index = _index(chunks)
    kept, dropped = [], []
    for f in findings:
        ok, reason = is_grounded(f, chunks, files, index)
        if ok:
            for ev in f.evidence:
                ev.ref = normalise_ref(ev.ref)
            kept.append(f)
        else:
            dropped.append((f, reason))
    return kept, dropped
