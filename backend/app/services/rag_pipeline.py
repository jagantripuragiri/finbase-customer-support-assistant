"""Orchestrates one customer turn:

    validate -> (rewrite follow-up) -> retrieve -> relevance gate
             -> LLM (grounded, structured) -> citation validation
             -> numeric verification (retry once) -> memory -> response
"""

from __future__ import annotations

import copy
import logging
import re
import time
import uuid
from collections import OrderedDict
from threading import Lock

from app.config import Settings, get_settings
from app.schemas.chat_schema import ChatResponse, Source
from app.services.embeddings import get_embedder, get_reranker
from app.services.guardrails import looks_like_injection, unsupported_numbers
from app.services.llm_service import GeminiLLM, LLMUnavailableError, format_context
from app.services.memory import ConversationMemory, Turn
from app.services.retriever import RetrievalResult, RetrievedChunk, Retriever
from app.services.vector_store import VectorStore

log = logging.getLogger("finbase.rag")

NOT_FOUND_MESSAGE = (
    "I couldn't find information about this in the FinBase knowledge base, so I can't answer it reliably. "
    "Please contact FinBase customer support for help with this question."
)
LLM_DOWN_MESSAGE = (
    "Our AI answer service is temporarily unavailable, so I can't compose an answer right now. "
    "The most relevant policy passages for your question are listed below."
)


class RAGPipeline:
    def __init__(self, settings: Settings | None = None, store: VectorStore | None = None,
                 llm: GeminiLLM | None = None, retriever: Retriever | None = None):
        self.settings = settings or get_settings()
        self.store = store or VectorStore(self.settings)
        self.retriever = retriever or Retriever(
            self.store, get_embedder(self.settings.embedding_model),
            get_reranker(self.settings.reranker_model) if self.settings.use_reranker else None,
            self.settings,
        )
        self.llm = llm or GeminiLLM(self.settings)
        self.memory = ConversationMemory(self.settings.memory_max_turns, self.settings.memory_ttl_s,
                                         self.settings.memory_max_conversations)
        self._cache: OrderedDict[str, ChatResponse] = OrderedDict()
        self._cache_lock = Lock()

    # ------------------------------------------------------------ helpers --

    @staticmethod
    def _cache_key(q: str) -> str:
        return re.sub(r"\W+", " ", q.lower()).strip()

    def _cache_get(self, key: str) -> ChatResponse | None:
        with self._cache_lock:
            hit = self._cache.get(key)
            if hit:
                self._cache.move_to_end(key)
            return copy.deepcopy(hit) if hit else None

    def _cache_put(self, key: str, resp: ChatResponse) -> None:
        with self._cache_lock:
            self._cache[key] = copy.deepcopy(resp)
            while len(self._cache) > self.settings.cache_size:
                self._cache.popitem(last=False)

    @staticmethod
    def _to_source(ref: int, c: RetrievedChunk) -> Source:
        m = c.metadata
        snippet = c.body if len(c.body) <= 600 else c.body[:600].rsplit(" ", 1)[0] + " …"
        return Source(
            ref=ref, document=m["source"], document_title=m["doc_title"], doc_code=m["doc_code"],
            effective_date=m["effective_date"], category=m["category"], category_label=m["category_label"],
            section=f"Section {m['section_num']}: {m['section_title']}" if m["section_num"] != "0" else "Document Overview",
            subsection=m.get("subsection", ""), page=m["page_start"], page_end=m["page_end"],
            chunk_type=m["chunk_type"], faq_ids=m.get("faq_ids", ""), clause_refs=m.get("clause_refs", ""),
            snippet=snippet, relevance=round(c.relevance, 3),
        )

    def _rewrite(self, question: str, history: list[Turn]) -> str:
        if not history:
            return question
        try:
            return self.llm.rewrite(question, history)
        except LLMUnavailableError:
            # Degrade gracefully: give the retriever the previous standalone
            # question as context instead of failing the request.
            return f"{history[-1].standalone_question} {question}"

    # --------------------------------------------------------------- main --

    def chat(self, question: str, conversation_id: str | None = None) -> ChatResponse:
        t0 = time.perf_counter()
        question = question.strip()
        if len(question) > self.settings.max_question_chars:
            question = question[: self.settings.max_question_chars]
        conversation_id = conversation_id or uuid.uuid4().hex
        warnings: list[str] = []

        if looks_like_injection(question):
            warnings.append("Your message contained instructions to change how the assistant works; "
                            "they were ignored and the answer uses only the FinBase knowledge base.")
            log.warning("prompt-injection pattern detected cid=%s", conversation_id)

        history = self.memory.history(conversation_id)
        standalone = self._rewrite(question, history)

        key = self._cache_key(standalone)
        cached = self._cache_get(key) if not warnings else None
        if cached:
            cached.conversation_id = conversation_id
            cached.standalone_question = standalone
            cached.cached = True
            cached.latency_ms = int((time.perf_counter() - t0) * 1000)
            self.memory.add(conversation_id, Turn(question, standalone, cached.answer))
            return cached

        retrieval = self.retriever.search(standalone)
        resp = self._answer(question, standalone, retrieval, conversation_id, warnings)
        resp.latency_ms = int((time.perf_counter() - t0) * 1000)

        if resp.status != "llm_unavailable":
            self.memory.add(conversation_id, Turn(question, standalone, resp.answer))
            if not warnings:
                self._cache_put(key, resp)

        log.info("chat cid=%s status=%s best=%.2f routed=%s chunks=%d latency_ms=%d q=%r",
                 conversation_id, resp.status, retrieval.best_score or float("nan"),
                 retrieval.routed_categories, len(retrieval.chunks), resp.latency_ms, standalone)
        return resp

    def _answer(self, question: str, standalone: str, retrieval: RetrievalResult,
                conversation_id: str, warnings: list[str]) -> ChatResponse:
        base = dict(conversation_id=conversation_id, standalone_question=standalone,
                    routed_categories=retrieval.routed_categories, latency_ms=0)

        # Safeguard 1 - relevance gate: nothing relevant enough -> abstain without calling the LLM.
        if not retrieval.sufficient:
            return ChatResponse(answer=NOT_FOUND_MESSAGE, status="not_found", grounded=True, sources=[],
                                confidence=None, warnings=warnings, **base)

        chunks = retrieval.chunks
        try:
            out = self.llm.answer(standalone, chunks)
            # Safeguard 4 - numeric verification against the retrieved context.
            context = format_context(chunks)
            bad = unsupported_numbers(out.answer, context, standalone) if out.status != "not_found" else []
            if bad:
                log.warning("unsupported numbers %s -> regenerating", bad)
                out = self.llm.answer(standalone, chunks, extra_instruction=(
                    f"Your previous draft contained figures not present in the passages: {', '.join(bad)}. "
                    "Rewrite the answer using only figures that appear verbatim in the passages."))
                bad = unsupported_numbers(out.answer, context, standalone) if out.status != "not_found" else []
        except LLMUnavailableError as e:
            log.error("LLM unavailable: %s", e)
            sources = [self._to_source(i, c) for i, c in enumerate(chunks, start=1)]
            return ChatResponse(answer=LLM_DOWN_MESSAGE, status="llm_unavailable", grounded=True,
                                sources=sources, confidence=max(s.relevance for s in sources),
                                warnings=warnings, **base)

        if out.status == "not_found":
            return ChatResponse(answer=out.answer or NOT_FOUND_MESSAGE, status="not_found", grounded=True,
                                sources=[], confidence=None, warnings=warnings, **base)

        # Safeguard 3 - citations come from retrieved metadata, never from model text.
        refs = sorted({n for n in out.citations if 1 <= n <= len(chunks)})
        refs += [int(n) for n in re.findall(r"\[(\d+)\]", out.answer) if 1 <= int(n) <= len(chunks) and int(n) not in refs]
        refs = sorted(set(refs)) or [1]
        answer = re.sub(r"\[(\d+)\]", lambda m: m.group(0) if 1 <= int(m.group(1)) <= len(chunks) else "", out.answer)
        sources = [self._to_source(n, chunks[n - 1]) for n in refs]

        grounded = not bad
        if bad:
            warnings.append("Some figures in this answer could not be verified against the source documents: "
                            + ", ".join(bad) + ". Please confirm with FinBase support.")

        return ChatResponse(answer=answer.strip(), status=out.status, grounded=grounded, sources=sources,
                            confidence=max(s.relevance for s in sources), warnings=warnings, **base)

    def reset(self, conversation_id: str) -> None:
        self.memory.clear(conversation_id)
