"""Retrieval evaluation + ablation study (no LLM calls - fully reproducible).

    python -m app.evaluation.evaluate_retrieval            # full ablation
    python -m app.evaluation.evaluate_retrieval --quick    # production config only

Metrics (computed over the answerable questions):
  Hit@K        at least one relevant chunk among the K chunks sent to the LLM
  Precision@K  share of the chunks sent to the LLM that are relevant
  Recall@K     share of the question's evidence groups covered by those chunks
               (multi-part / cross-document questions have >1 group)
  MRR@10       1 / rank of the first relevant chunk in the ranked candidates
Abstention (all questions):
  for each relevance threshold, how many answerable questions keep evidence
  and how many unanswerable questions are rejected before reaching the LLM.
"""

from __future__ import annotations

import argparse
import logging
import time
import uuid

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import get_settings
from app.evaluation.common import build_faq_index, load_dataset, unit_matches, write_json, RESULTS_DIR
from app.services.chunking import Chunk, chunk_document
from app.services.document_loader import load_all
from app.services.embeddings import get_embedder, get_reranker
from app.services.preprocessing import parse_document
from app.services.retriever import Retriever
from app.services.vector_store import VectorStore

logging.disable(logging.INFO)
log = logging.getLogger("eval")


# ------------------------------------------------------------ chunk sets --


def structured_chunks(docs, size: int, overlap: int, dedupe: bool = True) -> list[Chunk]:
    return [c for d in docs for c in chunk_document(parse_document(d), size, overlap, dedupe_faqs=dedupe)]


def naive_chunks(docs, size: int = 700, overlap: int = 100) -> list[Chunk]:
    """Baseline from the assignment guide: raw page text, fixed-size recursive
    splitting, no cleaning, no table handling, no section awareness."""
    import pymupdf

    splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap)
    out = []
    for d in docs:
        pdf = pymupdf.open(get_settings().data_dir / d.source)
        for pno, page in enumerate(pdf, start=1):
            for i, piece in enumerate(splitter.split_text(page.get_text())):
                meta = {"source": d.source, "category": d.category, "page_start": pno, "page_end": pno,
                        "chunk_type": "text", "section_num": "", "subsection": "", "naive": True,
                        "text_lc": piece.lower()}
                out.append(Chunk(id=f"{d.source}-{pno}-{i}", text=piece, body=piece, metadata=meta))
    return out


# ------------------------------------------------------------ evaluation --


def make_relevance(prod_records: list[dict]):
    faq_q = build_faq_index(prod_records)
    # Evidence pages, used only to label the naive baseline (it has no sections).
    def unit_pages(unit):
        pages = set()
        for r in prod_records:
            m = r["metadata"]
            if unit_matches(m, unit, faq_q):
                pages.update(range(m["page_start"], m["page_end"] + 1))
        return pages

    page_cache: dict[str, set] = {}

    def is_rel(meta: dict, unit: dict) -> bool:
        if meta.get("naive"):
            if "faq" in unit:
                # FAQ copies repeat on many pages: match on the question text instead of the page.
                q = faq_q.get((unit["source"], unit["faq"]), "")
                return meta["source"] == unit["source"] and bool(q) and q[:40].lower() in " ".join(meta["text_lc"].split())
            key = str(sorted(unit.items()))
            if key not in page_cache:
                page_cache[key] = unit_pages(unit)
            return meta["source"] == unit["source"] and meta["page_start"] in page_cache[key]
        return unit_matches(meta, unit, faq_q)

    return is_rel


def evaluate(retriever: Retriever, questions: list[dict], is_rel, k: int, **search_kw) -> dict:
    answerable = [q for q in questions if q.get("answerable", True)]
    hits = precisions = recalls = rr = 0.0
    per_q = []
    t0 = time.time()
    for q in answerable:
        res = retriever.search(q["question"], top_k=k, **search_kw)
        groups = q["evidence"]
        rel_flags = [any(is_rel(c.metadata, u) for g in groups for u in g) for c in res.chunks]
        covered = sum(1 for g in groups if any(is_rel(c.metadata, u) for c in res.chunks for u in g))
        first = next((i + 1 for i, c in enumerate(res.candidates[:10])
                      if any(is_rel(c.metadata, u) for g in groups for u in g)), None)
        hit = any(rel_flags)
        prec = sum(rel_flags) / len(res.chunks) if res.chunks else 0.0
        rec = covered / len(groups)
        hits += hit
        precisions += prec
        recalls += rec
        rr += 1.0 / first if first else 0.0
        per_q.append({
            "id": q["id"], "type": q["type"], "hit": hit, "precision": round(prec, 3), "recall": round(rec, 3),
            "first_relevant_rank": first, "routed": res.routed_categories,
            "retrieved": [f"{c.metadata['source']} | {c.metadata.get('section_path', 'p' + str(c.metadata['page_start']))}"
                          + (f" | {c.metadata['faq_question']}" if c.metadata.get("faq_question") else "")
                          for c in res.chunks],
        })
    n = len(answerable)
    return {
        "hit@k": round(hits / n, 3),
        "precision@k": round(precisions / n, 3),
        "recall@k": round(recalls / n, 3),
        "mrr@10": round(rr / n, 3),
        "ms_per_query": round(1000 * (time.time() - t0) / n, 1),
        "n_questions": n,
        "per_question": per_q,
    }


def abstention_sweep(retriever: Retriever, questions: list[dict], is_rel) -> list[dict]:
    """Best reranker score per question vs. a range of thresholds."""
    rows = []
    best = []
    for q in questions:
        res = retriever.search(q["question"], top_k=4)
        rel_scores = [c.rerank_score for c in res.candidates
                      if q.get("answerable", True) and any(is_rel(c.metadata, u) for g in q["evidence"] for u in g)]
        best.append((q, res.best_score, max(rel_scores) if rel_scores else None))
    for thr in [-8, -6, -5, -4, -3, -2, -1, 0, 1, 2]:
        ans = [b for b in best if b[0].get("answerable", True)]
        unans = [b for b in best if not b[0].get("answerable", True)]
        kept = sum(1 for _, _, r in ans if r is not None and r >= thr)
        rejected = sum(1 for _, s, _ in unans if s is None or s < thr)
        rows.append({"threshold": thr, "answerable_with_evidence_kept": f"{kept}/{len(ans)}",
                     "unanswerable_rejected_by_gate": f"{rejected}/{len(unans)}"})
    details = [{"id": q["id"], "answerable": q.get("answerable", True), "best_score": round(s, 2) if s is not None else None,
                "best_relevant_score": round(r, 2) if r is not None else None} for q, s, r in best]
    return rows, details


# ------------------------------------------------------------------ main --


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="evaluate the production configuration only")
    args = ap.parse_args()

    settings = get_settings()
    data = load_dataset()
    questions = data["questions"]
    docs = load_all(settings.data_dir)
    reranker = get_reranker()

    indexes: dict[tuple, VectorStore] = {}

    def index_for(name: str, chunks: list[Chunk], model: str) -> VectorStore:
        key = (name, model)
        if key not in indexes:
            t = time.time()
            store = VectorStore(settings, embedder=get_embedder(model), persist=False,
                                collection_name=f"eval_{uuid.uuid4().hex[:8]}")
            store.add_chunks(chunks)
            indexes[key] = store
            print(f"  indexed {name} with {model.split('/')[-1]}: {len(chunks)} chunks in {time.time() - t:.1f}s")
        return indexes[key]

    def retriever(name: str, chunks: list[Chunk], model: str | None = None, **overrides) -> Retriever:
        model = model or settings.embedding_model
        s = settings.model_copy(update=overrides)
        return Retriever(index_for(name, chunks, model), get_embedder(model), reranker, s)

    prod_chunks = structured_chunks(docs, settings.chunk_size, settings.chunk_overlap)
    prod_records = [{"id": c.id, "text": c.text, "metadata": c.metadata} for c in prod_chunks]
    is_rel = make_relevance(prod_records)
    K = settings.top_k

    experiments: list[dict] = []

    def run(group: str, label: str, r: Retriever, k: int = K, **kw) -> dict:
        m = evaluate(r, questions, is_rel, k, **kw)
        row = {"group": group, "config": label, "k": k, **{x: m[x] for x in ("hit@k", "precision@k", "recall@k", "mrr@10", "ms_per_query")}}
        experiments.append(row)
        print(f"  [{group}] {label:45} Hit {m['hit@k']:.3f}  P {m['precision@k']:.3f}  R {m['recall@k']:.3f}  MRR {m['mrr@10']:.3f}  {m['ms_per_query']}ms")
        return m

    print("Production configuration")
    prod = retriever("structured-900", prod_chunks)
    prod_metrics = run("production", f"hybrid + rerank, routing {settings.category_routing}, chunk {settings.chunk_size}", prod,
                       mode="hybrid", use_reranker=True, routing=settings.category_routing)

    if not args.quick:
        print("A. Retrieval method")
        for label, kw in [("dense only (MiniLM)", dict(mode="dense", use_reranker=False, routing="off")),
                          ("BM25 only", dict(mode="bm25", use_reranker=False, routing="off")),
                          ("hybrid (dense + BM25, RRF)", dict(mode="hybrid", use_reranker=False, routing="off")),
                          ("dense + rerank", dict(mode="dense", use_reranker=True, routing="off")),
                          ("hybrid + rerank", dict(mode="hybrid", use_reranker=True, routing="off"))]:
            run("A. method", label, prod, **kw)

        print("B. Category routing (hybrid + rerank)")
        for routing in ("off", "boost", "filter"):
            run("B. routing", f"routing = {routing}", prod, mode="hybrid", use_reranker=True, routing=routing)

        print("C. Chunking strategy (hybrid + rerank)")
        naive = naive_chunks(docs)
        run("C. chunking", "naive fixed 700/100, raw text (guide baseline)",
            retriever("naive-700", naive), mode="hybrid", use_reranker=True, routing=settings.category_routing)
        run("C. chunking", "naive fixed 700/100, dense only",
            retriever("naive-700", naive), mode="dense", use_reranker=False, routing="off")
        for size, ov in [(400, 60), (1500, 200)]:
            run("C. chunking", f"section-aware, chunk {size}/{ov}",
                retriever(f"structured-{size}", structured_chunks(docs, size, ov)),
                mode="hybrid", use_reranker=True, routing=settings.category_routing)
        run("C. chunking", f"section-aware, chunk {settings.chunk_size}/{settings.chunk_overlap} (production)",
            prod, mode="hybrid", use_reranker=True, routing=settings.category_routing)

        print("D. FAQ de-duplication")
        dup = structured_chunks(docs, settings.chunk_size, settings.chunk_overlap, dedupe=False)
        for label, kw in [("dense only", dict(mode="dense", use_reranker=False, routing="off")),
                          ("hybrid + rerank", dict(mode="hybrid", use_reranker=True, routing=settings.category_routing))]:
            run("D. faq dedupe", f"no dedupe ({len(dup)} chunks), {label}", retriever("structured-900-dup", dup), **kw)
            run("D. faq dedupe", f"dedupe ({len(prod_chunks)} chunks), {label}", prod, **kw)

        print("E. Embedding model")
        for model in ("sentence-transformers/all-MiniLM-L6-v2", "BAAI/bge-small-en-v1.5"):
            r = retriever("structured-900", prod_chunks, model=model)
            run("E. embeddings", f"{model.split('/')[-1]}, dense only", r, mode="dense", use_reranker=False, routing="off")
            run("E. embeddings", f"{model.split('/')[-1]}, hybrid + rerank", r, mode="hybrid", use_reranker=True, routing=settings.category_routing)

        print("F. Top-K")
        for k in (3, 4, 5, 6):
            run("F. top-k", f"top_k = {k}", prod, k=k, mode="hybrid", use_reranker=True, routing=settings.category_routing)

        print("H. Rerank candidate pool (latency vs quality)")
        for pool in (10, 20, 30):
            run("H. pool", f"candidate_pool = {pool}", retriever("structured-900", prod_chunks, candidate_pool=pool),
                mode="hybrid", use_reranker=True, routing=settings.category_routing)

    print("G. Abstention threshold sweep (production retriever)")
    sweep, sweep_details = abstention_sweep(prod, questions, is_rel)
    for row in sweep:
        print("  ", row)

    by_type: dict[str, dict] = {}
    for pq in prod_metrics["per_question"]:
        t = by_type.setdefault(pq["type"], {"n": 0, "hit": 0, "recall": 0.0})
        t["n"] += 1
        t["hit"] += pq["hit"]
        t["recall"] += pq["recall"]
    by_type = {k: {"n": v["n"], "hit@k": round(v["hit"] / v["n"], 3), "recall@k": round(v["recall"] / v["n"], 3)}
               for k, v in by_type.items()}

    summary = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "k": K,
        "production": {x: prod_metrics[x] for x in ("hit@k", "precision@k", "recall@k", "mrr@10", "ms_per_query", "n_questions")},
        "production_by_type": by_type,
        "experiments": experiments,
        "abstention_sweep": sweep,
        "rerank_min_score": settings.rerank_min_score,
    }
    write_json("retrieval_summary.json", summary)
    write_json("retrieval_details.json", {"per_question": prod_metrics["per_question"], "abstention": sweep_details})
    write_markdown(summary)
    print(f"\nWrote results to {RESULTS_DIR}")


def write_markdown(summary: dict) -> None:
    lines = ["# Retrieval evaluation", "", f"Generated {summary['generated_at']} - K = {summary['k']}, "
             f"{summary['production']['n_questions']} answerable questions.", "",
             "| Group | Configuration | K | Hit@K | Precision@K | Recall@K | MRR@10 | ms/query |",
             "|---|---|---|---|---|---|---|---|"]
    for e in summary["experiments"]:
        lines.append(f"| {e['group']} | {e['config']} | {e['k']} | {e['hit@k']:.3f} | {e['precision@k']:.3f} | "
                     f"{e['recall@k']:.3f} | {e['mrr@10']:.3f} | {e['ms_per_query']} |")
    lines += ["", "## Production config by question type", "", "| Type | n | Hit@K | Recall@K |", "|---|---|---|---|"]
    for t, v in sorted(summary["production_by_type"].items()):
        lines.append(f"| {t} | {v['n']} | {v['hit@k']:.3f} | {v['recall@k']:.3f} |")
    lines += ["", "## Abstention gate (reranker score threshold)", "",
              "| Threshold | Answerable questions keeping evidence | Unanswerable rejected before LLM |", "|---|---|---|"]
    for r in summary["abstention_sweep"]:
        lines.append(f"| {r['threshold']} | {r['answerable_with_evidence_kept']} | {r['unanswerable_rejected_by_gate']} |")
    (RESULTS_DIR / "retrieval_report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
