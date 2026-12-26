import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.schemas.chat_schema import ChatRequest, ChatResponse

router = APIRouter(prefix="/api", tags=["chat"])

# Small per-IP rate limit: protects the LLM quota of a public demo URL.
_RATE_LIMIT, _WINDOW_S = 20, 60
_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = Lock()


def _check_rate_limit(request: Request) -> None:
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0].strip()
    now = time.time()
    with _hits_lock:
        q = _hits[ip]
        while q and now - q[0] > _WINDOW_S:
            q.popleft()
        if len(q) >= _RATE_LIMIT:
            raise HTTPException(status_code=429, detail="Too many questions in a short time. Please wait a minute and try again.")
        q.append(now)


@router.post("/chat", response_model=ChatResponse, summary="Ask the FinBase support assistant a question")
async def chat(body: ChatRequest, request: Request) -> ChatResponse:
    """Runs the full RAG pipeline: follow-up rewriting, hybrid retrieval,
    reranking, relevance gating, grounded generation and citation building.
    Pass the returned `conversation_id` back to ask follow-up questions."""
    _check_rate_limit(request)
    pipeline = request.app.state.pipeline
    return await run_in_threadpool(pipeline.chat, body.question, body.conversation_id)


@router.delete("/chat/{conversation_id}", summary="Reset a conversation's memory")
async def reset_conversation(conversation_id: str, request: Request) -> dict:
    request.app.state.pipeline.reset(conversation_id)
    return {"conversation_id": conversation_id, "reset": True}


class RetrieveRequest(BaseModel):
    query: str = Field(..., min_length=1, examples=["What is the loan foreclosure charge?"])
    top_k: int | None = Field(default=None, ge=1, le=20)


@router.post("/retrieve", summary="Inspect retrieval only (no LLM) - for debugging and evaluation")
async def retrieve(body: RetrieveRequest, request: Request) -> dict:
    pipeline = request.app.state.pipeline
    res = await run_in_threadpool(pipeline.retriever.search, body.query, body.top_k)
    return {
        "query": res.query,
        "routed_categories": res.routed_categories,
        "sufficient": res.sufficient,
        "best_score": res.best_score,
        "chunks": [
            {
                "id": c.id,
                "source": c.metadata["source"],
                "section": c.metadata["section_path"],
                "page": c.metadata["page_start"],
                "chunk_type": c.metadata["chunk_type"],
                "rerank_score": c.rerank_score,
                "dense_score": c.dense_score,
                "bm25_score": c.bm25_score,
                "relevance": round(c.relevance, 3),
                "text": c.body,
            }
            for c in res.chunks
        ],
    }
