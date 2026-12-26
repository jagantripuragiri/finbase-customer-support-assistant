"""FinBase Customer Support Assistant - FastAPI entry point.

Run locally:  uvicorn app.main:app --reload
API docs:     http://127.0.0.1:8000/docs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.routes import chat, meta

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for noisy in ("httpx", "httpcore", "huggingface_hub", "chromadb", "google_genai"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("finbase")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.services.rag_pipeline import RAGPipeline
    from app.services.vector_store import VectorStore

    settings = get_settings()
    store = VectorStore(settings)
    # Recreates the index from the bundled PDFs if storage was wiped (e.g. an
    # ephemeral disk after a restart); otherwise this is a no-op hash check.
    report = store.ensure_index()
    log.info("Vector index %s: %d chunks (%.2fs)", report.action, report.chunk_count, report.seconds)
    app.state.pipeline = RAGPipeline(settings, store=store)
    if not settings.gemini_api_key:
        log.warning("GEMINI_API_KEY is not set - answers will fall back to showing retrieved passages.")
    yield


app = FastAPI(
    title="FinBase Customer Support Assistant",
    description="Retrieval-Augmented Generation over the FinBase financial knowledge base, "
                "with grounded answers and source citations.",
    version="1.0.0",
    lifespan=lifespan,
)

_settings = get_settings()
_origins = {_settings.frontend_url, "http://localhost:5173", "http://127.0.0.1:5173"}
_origins |= {o.strip() for o in _settings.extra_cors_origins.split(",") if o.strip()}
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(_origins),
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    msg = "; ".join(str(e.get("msg", "")).removeprefix("Value error, ") for e in exc.errors())
    return JSONResponse(status_code=422, content={"detail": msg or "Invalid request."})


@app.exception_handler(Exception)
async def unhandled_error(_: Request, exc: Exception):
    log.exception("Unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side. Please try again."})


@app.get("/", tags=["meta"])
def home() -> dict:
    return {"message": "FinBase API is running", "docs": "/docs", "chat_endpoint": "POST /api/chat"}


app.include_router(chat.router)
app.include_router(meta.router)
