"""Step 2 - Clean the extracted text and recover document structure.

Data-quality issues found by inspecting every PDF (see README "Document
preprocessing"):

* The rupee sign is extracted as a capital ``I`` ("I25,000"). We restore it to
  ``₹`` only when an ``I`` directly precedes a digit and is not part of a word,
  so amounts are never altered.
* Markdown artefacts leaked into the PDFs (``**bold**``, backticks, TOC links).
* Every visual line is a separate text line; sentences wrap mid-phrase and even
  across page breaks, so lines are re-joined into logical paragraphs.
* Each document repeats a block of 10 FAQs ten times (Q001-Q100). The copies
  are textually identical except for clause / tier / routing codes - these are
  merged (not deleted) in ``chunking.py`` and every code is preserved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.services.document_loader import Element, LoadedDocument

# ---------------------------------------------------------------- cleaning --

_RUPEE_RE = re.compile(r"(?<![A-Za-z0-9])I(?=\d)")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_WS_RE = re.compile(r"[ \t ]+")


def clean_text(text: str) -> str:
    text = _RUPEE_RE.sub("₹", text)
    text = _BOLD_RE.sub(r"\1", text)
    text = text.replace("**", "").replace("`", "")
    text = text.replace("’", "'").replace("‘", "'")
    text = _WS_RE.sub(" ", text)
    return text.strip()


def clean_rows(rows: list[list[str]]) -> list[list[str]]:
    return [[clean_text(c) for c in row] for row in rows]


# --------------------------------------------------------- line re-joining --

# Numbered sections ("Section 6: ...") plus the annexure sections that follow
# the FAQ directory in two documents ("Section KYC-EXT-001: ...").
SECTION_RE = re.compile(r"^Section (\d+|[A-Z]+(?:-[A-Z]+)*-EXT-\d+): (.+)$")
SUBSECTION_RE = re.compile(r"^(?:Section )?(\d+\.\d+):? ([A-Z(].{2,90})$")
FAQ_RE = re.compile(r"^Q(\d{3}): (.+)$")
_NEW_LINE_START = re.compile(
    r"^(•|\d+\. |Q\d{3}:|Section \d+|\d+\.\d+ [A-Z(]|Document Code:|Effective Date:|Issuing Authority:|Classification:)"
)
_FRONT_MATTER = re.compile(
    r"^(Document Code:|Effective Date:|Issuing Authority:|Classification:|Table of Contents|• \[Section)"
)


def _starts_new_line(text: str) -> bool:
    return bool(_NEW_LINE_START.match(text))


def rejoin_lines(elements: list[Element]) -> list[Element]:
    """Merge wrapped visual lines into logical lines. Tables are untouched and
    always break a paragraph."""
    out: list[Element] = []
    for el in elements:
        if el.kind == "table":
            out.append(Element(kind="table", page=el.page, rows=clean_rows(el.rows)))
            continue
        text = clean_text(el.text)
        if not text:
            continue
        prev = out[-1] if out else None
        # Only join lines typeset in the same font size: a heading (12pt) or FAQ
        # question (10pt) must never swallow the body text (8.5pt) below it.
        if prev is not None and prev.kind == "line" and prev.size == el.size and not _starts_new_line(text):
            prev_ends_sentence = prev.text.endswith((".", ":", "!", "?"))
            if not prev_ends_sentence or text[0].islower() or text[0] in ")]":
                joiner = "" if prev.text.endswith(("-", "/")) else " "
                prev.text = f"{prev.text}{joiner}{text}"
                continue
        out.append(Element(kind="line", page=el.page, text=text, size=el.size))
    return out


# ---------------------------------------------------------- structure tree --


@dataclass
class Block:
    kind: str                       # "text" | "table"
    page: int
    text: str = ""
    rows: list[list[str]] = field(default_factory=list)


@dataclass
class FaqItem:
    faq_id: str                     # "Q001"
    question: str
    answer: str
    clause_ref: str
    fields: dict[str, str]          # bullet "Key: value" pairs under the answer
    page: int


@dataclass
class SectionNode:
    section_num: str                # "6"
    section_title: str              # "Prepayment, Part-Payment, and Foreclosure Guidelines"
    sub_id: str = ""                # "6.2"
    sub_title: str = ""             # "Foreclosure Charges & Rules"
    blocks: list[Block] = field(default_factory=list)
    faqs: list[FaqItem] = field(default_factory=list)

    @property
    def is_faq(self) -> bool:
        return bool(self.faqs)

    @property
    def heading(self) -> str:
        h = f"Section {self.section_num}: {self.section_title}"
        if self.sub_id:
            h += f" > {self.sub_id} {self.sub_title}"
        return h

    @property
    def pages(self) -> list[int]:
        ps = [b.page for b in self.blocks] + [f.page for f in self.faqs]
        return ps or [0]


@dataclass
class ParsedDocument:
    doc: LoadedDocument
    issuing_authority: str
    classification: str
    sections: list[SectionNode]


_FAQ_SUFFIX_RE = re.compile(r"\s*\([A-Za-z ]*(?:case|query|inquiry)\s*\d+\)\s*$", re.I)
_CLAUSE_RE = re.compile(r"\[Reference[^\]]*?Clause\s+([A-Z0-9-]+)\]")
_FIELD_RE = re.compile(r"^•\s*([A-Z][A-Za-z /&()-]{2,40}):\s*(.+)$")


def _parse_faqs(lines: list[Element]) -> list[FaqItem]:
    items: list[FaqItem] = []
    current: dict | None = None
    for el in lines:
        m = FAQ_RE.match(el.text)
        if m:
            if current:
                items.append(_finish_faq(current))
            current = {"id": f"Q{m.group(1)}", "q": m.group(2), "body": [], "fields": {}, "page": el.page}
            continue
        if current is None:
            continue
        fm = _FIELD_RE.match(el.text)
        if fm and current["body"]:
            current["fields"][fm.group(1).strip()] = fm.group(2).strip()
        else:
            current["body"].append(el.text)
    if current:
        items.append(_finish_faq(current))
    return items


def _finish_faq(c: dict) -> FaqItem:
    body = " ".join(c["body"]).strip()
    clause = ""
    m = _CLAUSE_RE.search(body)
    if m:
        clause = m.group(1)
        body = (body[: m.start()] + body[m.end():]).strip()
        body = re.sub(r"\s+\.$", "", body)
    return FaqItem(
        faq_id=c["id"],
        question=_FAQ_SUFFIX_RE.sub("", c["q"]).strip(),
        answer=" ".join(body.split()),
        clause_ref=clause,
        fields=c["fields"],
        page=c["page"],
    )


def parse_document(doc: LoadedDocument) -> ParsedDocument:
    elements = rejoin_lines(doc.elements)
    authority = classification = ""
    sections: list[SectionNode] = []
    current: SectionNode | None = None
    faq_lines: list[Element] = []

    def flush_faqs():
        nonlocal faq_lines
        if current is not None and faq_lines:
            current.faqs = _parse_faqs(faq_lines)
        faq_lines = []

    for el in elements:
        if el.kind == "line":
            text = el.text
            if text.startswith("Issuing Authority:"):
                authority = text.split(":", 1)[1].strip()
                continue
            if text.startswith("Classification:"):
                classification = text.split(":", 1)[1].strip()
                continue
            if _FRONT_MATTER.match(text) or (current is None and text in doc.title):
                continue

            sm = SECTION_RE.match(text)
            if sm:
                flush_faqs()
                current = SectionNode(section_num=sm.group(1), section_title=sm.group(2).strip())
                sections.append(current)
                continue
            sub = SUBSECTION_RE.match(text)
            if sub and current is not None and not current.section_title.lower().endswith(("directory", ")")) \
                    and not text.endswith(".") and sub.group(1).split(".")[0] == current.section_num:
                flush_faqs()
                current = SectionNode(
                    section_num=current.section_num,
                    section_title=current.section_title,
                    sub_id=sub.group(1),
                    sub_title=sub.group(2).strip(),
                )
                sections.append(current)
                continue
            if current is None:
                continue
            if "FAQ" in current.section_title:
                faq_lines.append(el)
            else:
                current.blocks.append(Block(kind="text", page=el.page, text=text))
        else:
            if current is not None:
                current.blocks.append(Block(kind="table", page=el.page, rows=el.rows))
    flush_faqs()

    # Drop structural headers that carry no content of their own (e.g. a
    # top-level section whose text lives entirely in its subsections).
    sections = [s for s in sections if s.blocks or s.faqs]
    return ParsedDocument(doc=doc, issuing_authority=authority, classification=classification, sections=sections)
