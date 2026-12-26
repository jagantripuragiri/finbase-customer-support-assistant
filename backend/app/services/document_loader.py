"""Step 1 - Load the PDFs.

Produces an ordered stream of *elements* per document: plain text lines and
tables, each tagged with its page number. Tables are detected with PyMuPDF's
table finder so header/value alignment survives (plain text extraction
flattens every cell onto its own line, which destroys the row structure of
the FD rate matrix, card fee schedule, etc.).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from app.config import DOCUMENT_CATALOG


@dataclass
class Element:
    kind: str                      # "line" | "table"
    page: int                      # 1-based
    text: str = ""                 # for lines
    rows: list[list[str]] = field(default_factory=list)  # for tables (row 0 = header)
    size: float = 0.0              # font size of the line; headings are larger than body text


@dataclass
class LoadedDocument:
    source: str                    # filename, e.g. sample_5.pdf
    category: str
    category_label: str
    title: str
    doc_code: str
    effective_date: str
    sha256: str
    page_count: int
    elements: list[Element]


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _inside(bbox_line, bbox_table, tol: float = 1.0) -> bool:
    x0, y0, x1, y1 = bbox_line
    tx0, ty0, tx1, ty1 = bbox_table
    cy = (y0 + y1) / 2
    cx = (x0 + x1) / 2
    return tx0 - tol <= cx <= tx1 + tol and ty0 - tol <= cy <= ty1 + tol


def _clean_cell(cell: str | None) -> str:
    return " ".join((cell or "").split())


def _extract_page(page: pymupdf.Page, page_no: int) -> list[tuple[float, Element]]:
    """Return (y-position, element) pairs for one page in reading order."""
    tables = page.find_tables().tables
    table_boxes = [t.bbox for t in tables]
    items: list[tuple[float, Element]] = []

    for t in tables:
        rows = [[_clean_cell(c) for c in row] for row in t.extract()]
        rows = [r for r in rows if any(r)]
        if rows:
            items.append((t.bbox[1], Element(kind="table", page=page_no, rows=rows)))

    data = page.get_text("dict")
    for block in data["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            if any(_inside(line["bbox"], tb) for tb in table_boxes):
                continue
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                size = round(max(span["size"] for span in line["spans"]), 1)
                items.append((line["bbox"][1], Element(kind="line", page=page_no, text=text, size=size)))

    items.sort(key=lambda it: it[0])
    return items


def _merge_split_tables(elements: list[Element]) -> list[Element]:
    """A table that runs over a page break is returned as two tables. If a
    table is immediately followed by another table with the same column count
    whose first row is not a header-looking repeat, stitch them together."""
    merged: list[Element] = []
    for el in elements:
        prev = merged[-1] if merged else None
        if (
            el.kind == "table"
            and prev is not None
            and prev.kind == "table"
            and el.page == prev.page + 1
            and len(el.rows[0]) == len(prev.rows[0])
        ):
            body = el.rows[1:] if el.rows[0] == prev.rows[0] else el.rows
            prev.rows.extend(body)
            continue
        merged.append(el)
    return merged


_HEADER_PATTERNS = {
    "doc_code": re.compile(r"^Document Code:\s*(.+)$"),
    "effective_date": re.compile(r"^Effective Date:\s*(.+)$"),
}


def load_pdf(path: Path) -> LoadedDocument:
    doc = pymupdf.open(path)
    elements: list[Element] = []
    for i, page in enumerate(doc):
        elements.extend(el for _, el in _extract_page(page, i + 1))
    elements = _merge_split_tables(elements)

    # Document-level metadata lives in the first lines of page 1.
    meta = {"doc_code": "", "effective_date": ""}
    title_lines: list[str] = []
    for el in elements[:12]:
        if el.kind != "line":
            continue
        for key, pat in _HEADER_PATTERNS.items():
            m = pat.match(el.text)
            if m:
                meta[key] = m.group(1).strip()
        if not meta["doc_code"] and not el.text.startswith(("Document Code", "Effective")):
            title_lines.append(el.text)
    title = " ".join(title_lines).strip()

    catalog = DOCUMENT_CATALOG.get(path.name, {"category": "general", "label": "General"})
    return LoadedDocument(
        source=path.name,
        category=catalog["category"],
        category_label=catalog["label"],
        title=title,
        doc_code=meta["doc_code"],
        effective_date=meta["effective_date"],
        sha256=file_sha256(path),
        page_count=doc.page_count,
        elements=elements,
    )


def load_all(data_dir: Path) -> list[LoadedDocument]:
    pdfs = sorted(data_dir.glob("*.pdf"))
    if not pdfs:
        raise FileNotFoundError(f"No PDF documents found in {data_dir}")
    return [load_pdf(p) for p in pdfs]
