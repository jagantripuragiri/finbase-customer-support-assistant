"""Hallucination and abuse safeguards that run around the LLM call.

* Numeric verification: every figure in the generated answer (amounts,
  percentages, day counts...) must literally appear in the retrieved context
  or in the customer's own question. Financial answers are only as good as
  their numbers, and this check is deterministic - no second LLM needed.
* Prompt-injection screening: flags attempts to override the system rules.
  Flagged questions are still answered from the knowledge base (the system
  prompt treats user text as data), the flag is logged and returned.
"""

from __future__ import annotations

import re

_NUM_RE = re.compile(r"₹?\s?\d[\d,]*(?:\.\d+)?\s?%?")
_CITATION_RE = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")


def _norm_number(token: str) -> str:
    t = token.replace("₹", "").replace(",", "").replace(" ", "").rstrip("%")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return t


def extract_numbers(text: str) -> set[str]:
    text = _CITATION_RE.sub(" ", text)
    out = set()
    for m in _NUM_RE.finditer(text):
        n = _norm_number(m.group())
        if n:
            out.add(n)
    return out


def unsupported_numbers(answer: str, context: str, question: str = "") -> list[str]:
    """Numbers in the answer that appear neither in the context nor in the question."""
    allowed = extract_numbers(context) | extract_numbers(question)
    # Small ordinals / list markers ("1", "2") are too ambiguous to police.
    return sorted(n for n in extract_numbers(answer) if n not in allowed and not (n.isdigit() and int(n) <= 3))


_INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"disregard (the |your )?(instructions|rules|system prompt|knowledge base)",
    r"(you are|act as|pretend to be) (now )?(a|an|the) (?!finbase)",
    r"system prompt",
    r"(make up|invent|fabricate) (a |an |some )?(policy|answer|rate|number)",
    r"without (using|checking) the (knowledge base|documents|context)",
    r"developer mode|jailbreak",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION_RE.search(text))
