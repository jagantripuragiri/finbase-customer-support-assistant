import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app.config import DOCUMENT_CATALOG, get_settings

router = APIRouter(prefix="/api", tags=["knowledge base"])
EVAL_RESULTS = get_settings().data_dir.parent / "app" / "evaluation" / "results"


@router.get("/health", summary="Service health and index status")
async def health(request: Request) -> dict:
    s = get_settings()
    pipeline = getattr(request.app.state, "pipeline", None)
    return {
        "status": "ok" if pipeline else "starting",
        "indexed_chunks": pipeline.store.count() if pipeline else 0,
        "llm_configured": bool(s.gemini_api_key),
        "llm_model": s.llm_model,
        "embedding_model": s.embedding_model,
        "reranker_model": s.reranker_model if s.use_reranker else None,
        "retrieval": {"mode": s.retrieval_mode, "top_k": s.top_k, "category_routing": s.category_routing},
    }


@router.get("/documents", summary="List the indexed knowledge-base documents")
async def documents(request: Request) -> list[dict]:
    pipeline = request.app.state.pipeline
    per_doc: dict[str, dict] = {}
    for r in pipeline.retriever.records.values():
        m = r["metadata"]
        d = per_doc.setdefault(m["source"], {
            "document": m["source"], "title": m["doc_title"], "doc_code": m["doc_code"],
            "effective_date": m["effective_date"], "category": m["category"],
            "category_label": m["category_label"], "chunks": 0,
        })
        d["chunks"] += 1
    return [per_doc[k] for k in sorted(per_doc)]


@router.get("/documents/{filename}", summary="Download/view a source PDF")
async def document_file(filename: str):
    if filename not in DOCUMENT_CATALOG:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = get_settings().data_dir / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Document not found.")
    return FileResponse(path, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{filename}"'})


@router.get("/evaluation", summary="Latest offline evaluation results (powers the dashboard)")
async def evaluation() -> dict:
    out = {}
    for name in ("retrieval_summary.json", "answer_summary.json"):
        p = EVAL_RESULTS / name
        if p.exists():
            out[name.removesuffix("_summary.json")] = json.loads(p.read_text())
    if not out:
        raise HTTPException(status_code=404, detail="No evaluation results yet. Run the evaluation scripts.")
    return out
