"""Turn a data room folder into groundable text chunks.

PDF  -> one Chunk per page, ref "p.N"
xlsx -> one Chunk per non-empty row, ref "<Sheet>!R<row>", cells joined with " | "
"""
from __future__ import annotations

from pathlib import Path

import pymupdf
from openpyxl import load_workbook

from .models import Chunk

SUPPORTED = {".pdf", ".xlsx"}


def _fmt(v) -> str:
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def parse_pdf(path: Path) -> list[Chunk]:
    with pymupdf.open(path) as doc:
        return [Chunk(doc=path.name, ref=f"p.{i}", text=page.get_text())
                for i, page in enumerate(doc, start=1)]


def parse_xlsx(path: Path) -> list[Chunk]:
    chunks = []
    wb = load_workbook(path, data_only=True, read_only=True)
    for ws in wb.worksheets:
        for r, row in enumerate(ws.iter_rows(values_only=True), start=1):
            cells = [_fmt(v) for v in row if v is not None and str(v).strip() != ""]
            if cells:
                chunks.append(Chunk(doc=path.name, ref=f"{ws.title}!R{r}", text=" | ".join(cells)))
    wb.close()
    return chunks


def list_files(folder: Path) -> list[str]:
    return sorted(p.name for p in Path(folder).iterdir() if p.suffix.lower() in SUPPORTED)


def parse_dataroom(folder: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for name in list_files(folder):
        path = Path(folder) / name
        chunks += parse_pdf(path) if path.suffix.lower() == ".pdf" else parse_xlsx(path)
    return chunks


def xlsx_rows(path: Path) -> list[tuple[int, tuple]]:
    """(row_number, values) for every row of the first sheet; used by Python rules."""
    wb = load_workbook(path, data_only=True, read_only=True)
    ws = wb.worksheets[0]
    rows = [(r, row) for r, row in enumerate(ws.iter_rows(values_only=True), start=1)]
    wb.close()
    return rows
