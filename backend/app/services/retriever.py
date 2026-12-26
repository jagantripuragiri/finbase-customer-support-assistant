"""Step 6 - Retrieval: hybrid search + category routing + cross-encoder rerank.

Pipeline for one query::

    query --+--> dense (MiniLM, Chroma cosine) ---+
            |                                    +--> Reciprocal Rank Fusion
            +--> sparse (BM25 keyword) ----------+        (+ category boost)
                                                          |
                                         cross-encoder rerank (top pool)
                                                          |
                                    relevance gate + top-k  --> chunks for the LLM

Why hybrid: dense vectors capture paraphrases ("close my loan early" ~
"foreclosure") while BM25 nails exact tokens the embedding model blurs -
product names (Neo/Luxe/Metal), codes (U69, 15G), and numbers.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from rank_bm25 import BM25Okapi

from app.config import Settings, get_settings
from app.services.embeddings import Embedder, Reranker

# --------------------------------------------------------- category router --

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "fixed_deposits_wealth": [
        "fixed deposit", "fd", "fds", "deposit", "tds", "15g", "15h", "mutual fund", "sip", "digital gold",
        "gold", "silver", "wealth", "maturity", "premature", "crypto", "bitcoin", "ethereum", "intraday",
        "dicgc", "insured", "farmland", "agricultural",
    ],
    "payments_upi": [
        "upi", "pin reset", "reset my pin", "refund", "reversal", "reversed", "failed transaction",
        "failed payment", "chargeback", "merchant", "provisional credit", "u69", "npci", "compensation",
        "debited", "deducted", "dispute",
    ],
    "credit_cards": [
        "credit card", "card", "neo", "luxe", "metal", "cashback", "lounge", "markup", "foreign currency",
        "annual fee", "joining fee", "minimum amount due", "mad", "grace period", "credit limit",
        "cash advance", "late payment", "statement",
    ],
    "savings_banking": [
        "savings", "saving account", "minimum balance", "zero balance", "atm", "imps", "neft", "rtgs",
        "debit card", "account closure", "close my account", "interest credited", "balance",
    ],
    "personal_loans": [
        "loan", "emi", "foreclosure", "foreclose", "prepayment", "part-payment", "prepay", "cibil",
        "credit score", "processing fee", "noc", "tenure", "bounce", "borrower", "lending",
    ],
    "kyc_security": [
        "kyc", "video kyc", "aadhaar", "pan card", "passport", "ovd", "dormant", "inactive", "fraud",
        "2fa", "two-factor", "helpline", "block my", "freeze", "liability", "unauthorized", "voter id",
        "driving license", "reactivate",
    ],
}


def route_query(query: str) -> list[str]:
    """Keyword router. Returns the most likely categories, or [] when the query
    is ambiguous/unknown (then no routing is applied)."""
    q = f" {query.lower()} "
    scores = {}
    for cat, kws in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in kws if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", q))
        if score:
            scores[cat] = score
    if not scores:
        return []
    top = max(scores.values())
    cats = [c for c, s in scores.items() if s >= max(1, top - 0)]
    return cats if len(cats) <= 2 else []


# --------------------------------------------------------------- BM25 bits --

_STOP = set("""a an the is are was were be been of to in on for at by with from and or as it its this that these
those what which who whom how when where why do does did can could should would will shall may might i my me we
our you your they their there here any some about into than then so if not no yes please tell much many""".split())
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")


def tokenize(text: str) -> list[str]:
    toks = []
    for t in _TOKEN_RE.findall(text.lower()):
        t = t.replace(",", "")
        if t in _STOP:
            continue
        if len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]  # crude plural folding: charges -> charge
        toks.append(t)
    return toks


# ---------------------------------------------------------------- results --


@dataclass
class RetrievedChunk:
    id: str
    text: str
    metadata: dict
    dense_score: float | None = None
    bm25_score: float | None = None
    fused_score: float = 0.0
    rerank_score: float | None = None

    @property
    def body(self) -> str:
        return self.text.split("\n", 1)[1] if "\n" in self.text else self.text

    @property
    def relevance(self) -> float:
        """0-1 relevance indicator shown in the UI."""
        if self.rerank_score is not None:
            return 1.0 / (1.0 + math.exp(-self.rerank_score))
        return max(0.0, min(1.0, self.dense_score or 0.0))


@dataclass
class RetrievalResult:
    query: str
    chunks: list[RetrievedChunk]
    routed_categories: list[str]
    sufficient: bool
    best_score: float | None
    candidates: list[RetrievedChunk] = field(default_factory=list)  # pre-gate ranking (for eval/debug)


class Retriever:
    def __init__(self, store, embedder: Embedder, reranker: Reranker | None = None,
                 settings: Settings | None = None):
        self.store = store
        self.embedder = embedder
        self.reranker = reranker
        self.settings = settings or get_settings()
        self.refresh()

    def refresh(self) -> None:
        """(Re)build the in-memory BM25 index from what is stored in the vector DB."""
        self.records = {r["id"]: r for r in self.store.all_records()}
        self._ids = list(self.records)
        corpus = [tokenize(self.records[i]["text"]) for i in self._ids]
        self.bm25 = BM25Okapi(corpus) if corpus else None

    # -------------------------------------------------------------- search --

    def _dense(self, query: str, n: int, cats: list[str] | None) -> list[tuple[str, float]]:
        where = {"category": {"$in": cats}} if cats else None
        return self.store.query(self.embedder.embed_query(query), n, where)

    def _sparse(self, query: str, n: int, cats: list[str] | None) -> list[tuple[str, float]]:
        if self.bm25 is None:
            return []
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(zip(self._ids, scores), key=lambda x: -x[1])
        if cats:
            ranked = [r for r in ranked if self.records[r[0]]["metadata"]["category"] in cats]
        return [r for r in ranked[:n] if r[1] > 0]

    def search(self, query: str, top_k: int | None = None, mode: str | None = None,
               routing: str | None = None, use_reranker: bool | None = None) -> RetrievalResult:
        s = self.settings
        top_k = top_k or s.top_k
        mode = mode or s.retrieval_mode
        routing = routing or s.category_routing
        use_reranker = s.use_reranker if use_reranker is None else use_reranker
        pool = s.candidate_pool

        # Always computed (logged + returned for transparency); only applied when routing is on.
        cats = route_query(query)
        filt = cats if routing == "filter" and cats else None

        cands: dict[str, RetrievedChunk] = {}

        def get(cid: str) -> RetrievedChunk:
            if cid not in cands:
                r = self.records[cid]
                cands[cid] = RetrievedChunk(id=cid, text=r["text"], metadata=r["metadata"])
            return cands[cid]

        k_rrf = 60
        if mode in ("dense", "hybrid"):
            for rank, (cid, sim) in enumerate(self._dense(query, pool, filt)):
                c = get(cid)
                c.dense_score = sim
                c.fused_score += 1.0 / (k_rrf + rank + 1)
        if mode in ("bm25", "hybrid"):
            for rank, (cid, sc) in enumerate(self._sparse(query, pool, filt)):
                c = get(cid)
                c.bm25_score = float(sc)
                c.fused_score += 1.0 / (k_rrf + rank + 1)
        if routing == "boost" and cats:
            for c in cands.values():
                if c.metadata["category"] in cats:
                    c.fused_score += 0.5 / (k_rrf + 1)

        ranked = sorted(cands.values(), key=lambda c: -c.fused_score)[:pool]

        if use_reranker and self.reranker is not None and ranked:
            scores = self.reranker.score(query, [c.text for c in ranked])
            for c, sc in zip(ranked, scores):
                c.rerank_score = sc
            ranked.sort(key=lambda c: -(c.rerank_score or -1e9))
            best = ranked[0].rerank_score
            kept = [c for c in ranked if (c.rerank_score or -1e9) >= s.rerank_min_score]
        else:
            if mode == "bm25":
                best = ranked[0].bm25_score if ranked else None
                kept = ranked
            else:
                dense_ranked = [c for c in ranked if c.dense_score is not None]
                best = max((c.dense_score for c in dense_ranked), default=None)
                kept = [c for c in ranked if (c.dense_score or 0) >= s.dense_min_similarity or c.dense_score is None]

        chosen = kept[:top_k]
        return RetrievalResult(
            query=query,
            chunks=chosen,
            routed_categories=cats,
            sufficient=bool(chosen),
            best_score=best,
            candidates=ranked,
        )
