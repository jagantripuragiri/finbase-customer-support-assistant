"""Shared helpers for the evaluation scripts: dataset loading, relevance
labelling and fact matching."""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.services.guardrails import extract_numbers

EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"
DATASET = EVAL_DIR / "test_questions.json"


def load_dataset() -> dict:
    return json.loads(DATASET.read_text())


# --------------------------------------------------------- relevance labels --


def unit_matches(meta: dict, unit: dict, faq_questions: dict[tuple[str, str], str]) -> bool:
    """Does a chunk (by metadata) match one evidence unit?

    * {"section": "6.2"} matches chunks of subsection 6.2
    * {"section": "21"}  matches every chunk of section 21 (incl. its subsections)
    * {"faq": "Q001"}    matches the FAQ chunk for that question - by question
      text, so it also matches duplicate copies (Q011, Q021...) when FAQ
      de-duplication is switched off in an ablation.
    """
    if meta.get("source") != unit["source"]:
        return False
    if "faq" in unit:
        q = faq_questions.get((unit["source"], unit["faq"]))
        return meta.get("chunk_type") == "faq" and q is not None and meta.get("faq_question") == q
    sec = unit["section"]
    if "." in sec:
        return str(meta.get("subsection", "")).startswith(sec + " ")
    return str(meta.get("section_num")) == sec


def build_faq_index(records: list[dict]) -> dict[tuple[str, str], str]:
    """(source, faq_id) -> question text, from the production chunk metadata."""
    out = {}
    for r in records:
        m = r["metadata"]
        if m.get("chunk_type") == "faq":
            for fid in str(m.get("faq_ids", "")).split(", "):
                if fid:
                    out[(m["source"], fid)] = m["faq_question"]
    return out


# ------------------------------------------------------------ fact matching --

_NUMERIC_FACT = re.compile(r"^₹?[\d,]+(?:\.\d+)?%?$")


def fact_present(fact: str | list[str], answer: str) -> bool:
    """A fact is a string or a list of alternatives (any one is enough).
    Numeric facts are compared after normalisation (₹1,00,000 == 100000,
    8.00% == 8%); text facts are case-insensitive substring matches."""
    if isinstance(fact, list):
        return any(fact_present(f, answer) for f in fact)
    if _NUMERIC_FACT.match(fact):
        return next(iter(extract_numbers(fact))) in extract_numbers(answer)
    norm = lambda s: re.sub(r"\s+", " ", s.lower().replace("‑", "-"))  # noqa: E731
    return norm(fact) in norm(answer)


def write_json(name: str, data) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    p = RESULTS_DIR / name
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return p
