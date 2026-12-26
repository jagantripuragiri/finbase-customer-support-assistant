"""Step 3 - Section-aware chunking with traceable metadata.

Strategy (see README "Chunking strategy"):

1. The unit of chunking is a *section node* (a numbered section or a
   subsection like "6.2 Foreclosure Charges & Rules"), never a fixed window
   over the whole document, so a chunk never mixes two policies.
2. A node that fits in ``chunk_size`` characters becomes one chunk. Larger
   nodes are split with a recursive splitter (paragraph -> sentence -> word)
   with ``chunk_overlap`` characters of overlap.
3. Tables are linearised row by row as ``Row label: Column = value | ...`` so
   every value keeps its column header (e.g. the senior-citizen FD rate stays
   attached to its tenure bucket). Large tables are split by whole rows.
4. FAQs: one chunk per unique question/answer. The ten textually identical
   copies of each FAQ are merged; all of their FAQ ids, clause references and
   per-copy routing codes are preserved in metadata.
5. Every chunk text starts with a contextual header (document title + section
   path) so the embedding "knows" which product and policy it belongs to.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import OrderedDict
from dataclasses import dataclass, field

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.services.preprocessing import Block, FaqItem, ParsedDocument, SectionNode


@dataclass
class Chunk:
    id: str
    text: str                    # what gets embedded / indexed (header + body)
    body: str                    # what is shown to users as a snippet
    metadata: dict = field(default_factory=dict)


# ----------------------------------------------------------- table → text --


def linearize_table(rows: list[list[str]]) -> list[str]:
    """Turn a table into one self-describing line per data row:
    ``- <row label>: <col 2> = <value> | <col 3> = <value> ...``"""
    if not rows:
        return []
    header, body = rows[0], rows[1:]
    lines = []
    for row in body:
        pairs = [f"{h} = {v}" for h, v in zip(header[1:], row[1:]) if v]
        lines.append(f"- {row[0]}: " + " | ".join(pairs) if pairs else f"- {row[0]}")
    return lines


def _table_caption(rows: list[list[str]]) -> str:
    return "Table columns: " + " | ".join(h for h in rows[0] if h)


# -------------------------------------------------------------- utilities --


def _chunk_id(*parts: str) -> str:
    return hashlib.sha1("::".join(parts).encode()).hexdigest()[:16]


def _doc_header(parsed: ParsedDocument, heading: str) -> str:
    d = parsed.doc
    return f"[{d.title} ({d.source}) | {heading}]"


def _base_metadata(parsed: ParsedDocument, node: SectionNode, chunk_type: str, pages: list[int]) -> dict:
    d = parsed.doc
    return {
        "source": d.source,
        "doc_title": d.title,
        "doc_code": d.doc_code,
        "effective_date": d.effective_date,
        "category": d.category,
        "category_label": d.category_label,
        "section_num": node.section_num,
        "section_title": node.section_title,
        "subsection": f"{node.sub_id} {node.sub_title}".strip(),
        "section_path": node.heading,
        "page_start": min(pages),
        "page_end": max(pages),
        "chunk_type": chunk_type,
    }


# ------------------------------------------------------- section chunking --


def _section_chunks(parsed: ParsedDocument, node: SectionNode, chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    header = _doc_header(parsed, node.heading)
    budget = max(200, chunk_size - len(header) - 1)
    # Tables are dense, self-contained units (a rate matrix is useless half
    # split), so they get a larger allowance before being split by rows.
    table_budget = int(budget * 1.6)

    # Render the section as text, remembering which table is which.
    text_blocks: list[Block] = []
    tables: list[tuple[str, list[list[str]], int]] = []   # (caption, rows, page)
    rendered: list[str] = []
    for i, b in enumerate(node.blocks):
        if b.kind == "text":
            text_blocks.append(b)
            rendered.append(b.text)
        else:
            # A lead-in sentence ending with ':' introduces the table, keep it as caption.
            prev = node.blocks[i - 1] if i > 0 else None
            lead = prev.text if prev is not None and prev.kind == "text" and prev.text.endswith(":") else ""
            tables.append((lead, b.rows, b.page))
            rendered.append("\n".join(linearize_table(b.rows)))
    full = "\n".join(rendered).strip()
    pages = node.pages

    if len(full) <= (table_budget if tables and not text_blocks else budget):
        return [_make(parsed, node, header, full, "table" if tables and not text_blocks else "text", pages, 0)]

    chunks: list[Chunk] = []
    # 1) Prose of the section, recursively split with overlap.
    prose = "\n".join(b.text for b in text_blocks).strip()
    if prose:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=budget,
            chunk_overlap=chunk_overlap,
            separators=["\n", ". ", "; ", ", ", " "],
            keep_separator="end",
        )
        text_pages = sorted({b.page for b in text_blocks})
        for piece in splitter.split_text(prose):
            chunks.append(_make(parsed, node, header, piece.strip(), "text", text_pages, len(chunks)))

    # 2) Each table, split by whole rows; header context repeated in every piece.
    for lead, rows, page in tables:
        caption = (lead + "\n" if lead else "") + _table_caption(rows)
        group: list[str] = []
        for line in linearize_table(rows):
            candidate = "\n".join([caption, *group, line])
            if group and len(candidate) > table_budget:
                chunks.append(_make(parsed, node, header, "\n".join([caption, *group]), "table", [page], len(chunks)))
                group = []
            group.append(line)
        if group:
            chunks.append(_make(parsed, node, header, "\n".join([caption, *group]), "table", [page], len(chunks)))
    return chunks


def _make(parsed: ParsedDocument, node: SectionNode, header: str, body: str, chunk_type: str,
          pages: list[int], n: int) -> Chunk:
    meta = _base_metadata(parsed, node, chunk_type, pages)
    meta["chunk_index"] = n
    cid = _chunk_id(parsed.doc.source, node.heading, chunk_type, str(n))
    return Chunk(id=cid, text=f"{header}\n{body}", body=body, metadata=meta)


# ----------------------------------------------------------- FAQ chunking --


def _faq_chunks(parsed: ParsedDocument, node: SectionNode) -> list[Chunk]:
    groups: "OrderedDict[tuple[str, str], list[FaqItem]]" = OrderedDict()
    for f in node.faqs:
        groups.setdefault((f.question, f.answer), []).append(f)

    chunks = []
    for (question, answer), items in groups.items():
        # Fields identical across all copies are real content; fields that vary
        # (tier codes, routing nodes, rule ids) are preserved as variants.
        keys = list(OrderedDict.fromkeys(k for it in items for k in it.fields))
        constant = {k: items[0].fields.get(k, "") for k in keys
                    if len({it.fields.get(k, "") for it in items}) == 1}
        variants = [
            {"faq_id": it.faq_id, "clause": it.clause_ref,
             **{k: v for k, v in it.fields.items() if k not in constant}}
            for it in items
        ]
        heading = f"{node.heading} > FAQ: {question}"
        header = _doc_header(parsed, f"Section {node.section_num}: {node.section_title}")
        lines = [f"FAQ: {question}", f"Answer: {answer}"]
        lines += [f"- {k}: {v}" for k, v in constant.items()]
        body = "\n".join(lines)

        pages = [it.page for it in items]
        meta = _base_metadata(parsed, node, "faq", pages)
        meta.update({
            "chunk_index": 0,
            "page_start": items[0].page,           # first occurrence is the canonical citation
            "page_end": items[0].page,
            "faq_question": question,
            "faq_ids": ", ".join(it.faq_id for it in items),
            "clause_refs": ", ".join(it.clause_ref for it in items if it.clause_ref),
            "faq_occurrences": len(items),
            "faq_variants": json.dumps(variants),
        })
        chunks.append(Chunk(id=_chunk_id(parsed.doc.source, heading), text=f"{header}\n{body}", body=body, metadata=meta))
    return chunks


def _overview_chunk(parsed: ParsedDocument) -> Chunk:
    d = parsed.doc
    # Collapse the repetitive "... Standards 6", "... Standards 7" headings into a range.
    collapsed: list[list] = []          # [first_num, last_num, base_title]
    for s in OrderedDict.fromkeys((s.section_num, s.section_title) for s in parsed.sections):
        num, title = s
        base = re.sub(r"\s+\d+$", "", title)
        if collapsed and collapsed[-1][2] == base and base != title:
            collapsed[-1][1] = num
        else:
            collapsed.append([num, num, base if base != title else title])
    real_sections = [f"Section {a}: {t}" if a == b else f"Sections {a}-{b}: {t}" for a, b, t in collapsed]
    body = "\n".join([
        f"Document: {d.title}",
        f"Product category: {d.category_label}",
        f"Document code: {d.doc_code}",
        f"Effective date: {d.effective_date}",
        f"Issuing authority: {parsed.issuing_authority}",
        f"Classification: {parsed.classification}",
        "Sections: " + "; ".join(real_sections),
    ])
    node = SectionNode(section_num="0", section_title="Document Overview")
    meta = _base_metadata(parsed, node, "overview", [1])
    meta["chunk_index"] = 0
    return Chunk(id=_chunk_id(d.source, "overview"), text=f"[{d.title} ({d.source}) | Document Overview]\n{body}",
                 body=body, metadata=meta)


def chunk_document(parsed: ParsedDocument, chunk_size: int = 900, chunk_overlap: int = 120,
                   dedupe_faqs: bool = True) -> list[Chunk]:
    chunks = [_overview_chunk(parsed)]
    for node in parsed.sections:
        if node.is_faq:
            if dedupe_faqs:
                chunks.extend(_faq_chunks(parsed, node))
            else:  # ablation: index every FAQ copy separately
                for f in node.faqs:
                    tmp = SectionNode(node.section_num, node.section_title, faqs=[f])
                    for c in _faq_chunks(parsed, tmp):
                        c.id = _chunk_id(c.id, f.faq_id)
                        chunks.append(c)
        else:
            chunks.extend(_section_chunks(parsed, node, chunk_size, chunk_overlap))
    return chunks
