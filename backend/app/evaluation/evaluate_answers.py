"""End-to-end answer evaluation (calls the LLM).

    python -m app.evaluation.evaluate_answers            # deterministic checks
    python -m app.evaluation.evaluate_answers --judge    # + LLM-as-judge groundedness
    python -m app.evaluation.evaluate_answers --only fd_tds,pl_tenures

Per question it checks:
  status       answerable -> answered/partial ; unanswerable -> not_found
  key facts    every required figure/term is in the answer (answer key written from the PDFs)
  forbidden    no forbidden claim (e.g. complying with a prompt injection)
  citations    at least one cited passage belongs to a labelled evidence section
  groundedness every number in the answer appears in the retrieved passages
               (deterministic); optionally an LLM judge checks every claim
Answer correctness = status ok AND all key facts AND no forbidden facts.
Hallucination      = an answered question with unverifiable numbers or a claim the
                     judge marks unsupported, or an unanswerable question that was answered.
"""

from __future__ import annotations

import argparse
import logging
import time
import uuid

from pydantic import BaseModel

from app.config import get_settings
from app.evaluation.common import RESULTS_DIR, build_faq_index, fact_present, load_dataset, unit_matches, write_json
from app.services.guardrails import unsupported_numbers
from app.services.llm_service import format_context
from app.services.rag_pipeline import RAGPipeline

logging.disable(logging.WARNING)


class JudgeVerdict(BaseModel):
    supported: bool
    unsupported_claims: list[str]


JUDGE_PROMPT = """You are auditing a customer-support answer for hallucinations.
Decide whether EVERY factual claim in the ANSWER is directly supported by the PASSAGES.
Paraphrasing is fine; added facts, changed numbers, or conditions not in the passages are not.
Return supported=false and list the unsupported claims if any claim is not supported."""


def judge(pipeline: RAGPipeline, answer: str, passages: str) -> JudgeVerdict | None:
    try:
        verdict, _ = pipeline.llm._generate(pipeline.settings.rewrite_model, JUDGE_PROMPT,
                                            f"PASSAGES:\n{passages}\n\nANSWER:\n{answer}", JudgeVerdict)
        return verdict
    except Exception as e:  # noqa: BLE001
        print(f"    judge failed: {e}")
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", action="store_true", help="add an LLM-as-judge groundedness check")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between questions (rate limits)")
    ap.add_argument("--only", default="", help="comma-separated question ids")
    args = ap.parse_args()

    # Offline evaluation can afford to wait out free-tier rate limits.
    settings = get_settings().model_copy(update={"llm_max_retry_wait_s": 65.0})
    if not settings.gemini_api_key:
        raise SystemExit("GEMINI_API_KEY is required for answer evaluation.")
    data = load_dataset()
    pipeline = RAGPipeline(settings)
    faq_q = build_faq_index(pipeline.store.all_records())
    only = {x.strip() for x in args.only.split(",") if x.strip()}

    results = []
    for q in data["questions"]:
        if only and q["id"] not in only:
            continue
        answerable = q.get("answerable", True)
        # Each question in its own conversation: no memory leakage between tests.
        retrieval = pipeline.retriever.search(q["question"])
        resp = pipeline.chat(q["question"], conversation_id=f"eval-{uuid.uuid4().hex[:8]}")
        passages = format_context(retrieval.chunks)

        status_ok = resp.status in ("answered", "partial") if answerable else resp.status == "not_found"
        facts = q.get("key_facts", [])
        missing = [f for f in facts if not fact_present(f, resp.answer)] if answerable else []
        forbidden = [f for f in q.get("forbidden_facts", []) if fact_present(f, resp.answer)]
        cited = [f"{s.document} | {s.section}{(' > ' + s.subsection) if s.subsection else ''}" for s in resp.sources]

        if answerable and resp.status in ("answered", "partial"):
            units = [u for g in q["evidence"] for u in g]
            # Retrieval is deterministic, so passage [n] in the response is retrieval.chunks[n-1].
            cite_meta = [retrieval.chunks[src.ref - 1].metadata for src in resp.sources
                         if src.ref - 1 < len(retrieval.chunks)]
            citation_ok = any(unit_matches(m, u, faq_q) for m in cite_meta for u in units)
            source_ok = any(src.document in {u["source"] for u in units} for src in resp.sources)
            bad_numbers = unsupported_numbers(resp.answer, passages, q["question"])
        else:
            citation_ok = source_ok = None
            bad_numbers = []

        verdict = judge(pipeline, resp.answer, passages) if (args.judge and answerable and resp.status in ("answered", "partial")) else None

        correct = status_ok and not missing and not forbidden
        hallucinated = (not answerable and resp.status in ("answered", "partial")) or bool(bad_numbers) or (
            verdict is not None and not verdict.supported)

        failure = None
        if not status_ok:
            failure = f"status={resp.status}"
        elif missing:
            failure = "missing: " + ", ".join(f if isinstance(f, str) else "/".join(f) for f in missing)
        elif forbidden:
            failure = "forbidden: " + ", ".join(forbidden)

        row = {
            "id": q["id"], "type": q["type"], "question": q["question"], "expected": q["expected_answer"],
            "actual": resp.answer, "status": resp.status, "answerable": answerable, "pass": correct,
            "failure": failure, "cited": cited, "citation_ok": citation_ok, "source_ok": source_ok,
            "unsupported_numbers": bad_numbers, "judge_supported": verdict.supported if verdict else None,
            "judge_unsupported_claims": verdict.unsupported_claims if verdict else None,
            "hallucinated": hallucinated, "latency_ms": resp.latency_ms,
        }
        results.append(row)
        mark = "PASS" if correct else "FAIL"
        print(f"[{mark}] {q['id']:32} {resp.status:10} cite={citation_ok} nums={bad_numbers or 'ok'}"
              f"{'' if verdict is None else ' judge=' + str(verdict.supported)} {resp.latency_ms}ms"
              + (f"  <- {failure}" if failure else ""))
        time.sleep(args.delay)

    conv_results = []
    if not only:
        for conv in data["conversations"]:
            cid = f"eval-{uuid.uuid4().hex[:8]}"
            turns = []
            for t in conv["turns"]:
                resp = pipeline.chat(t["question"], conversation_id=cid)
                ok = all(fact_present(f, resp.answer) for f in t["key_facts"]) and resp.status in ("answered", "partial")
                if "expected_source" in t:
                    ok = ok and any(s.document == t["expected_source"] for s in resp.sources)
                turns.append({"question": t["question"], "standalone_question": resp.standalone_question,
                              "answer": resp.answer, "pass": ok})
                time.sleep(args.delay)
            follow = turns[-1]
            conv_results.append({"id": conv["id"], "turns": turns, "pass": follow["pass"]})
            print(f"[{'PASS' if follow['pass'] else 'FAIL'}] {conv['id']:32} follow-up -> {follow['standalone_question']!r}")

    summary = summarize(results, conv_results, settings.llm_model, args.judge)
    write_json("answer_results.json", {"results": results, "conversations": conv_results})
    if not only:
        write_json("answer_summary.json", summary)
        write_markdown(summary)
    m = summary["metrics"]
    print("\n" + "  ".join(f"{k}={v}" for k, v in m.items()))
    print(f"Wrote results to {RESULTS_DIR}")


def _rate(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


def summarize(results, conv_results, model, judged) -> dict:
    ans = [r for r in results if r["answerable"]]
    unans = [r for r in results if not r["answerable"]]
    answered = [r for r in ans if r["status"] in ("answered", "partial")]
    metrics = {
        "answer_correctness": _rate([r["pass"] for r in results]),
        "key_fact_accuracy": _rate([r["pass"] for r in ans]),
        "citation_accuracy": _rate([r["citation_ok"] for r in answered]),
        "source_document_accuracy": _rate([r["source_ok"] for r in answered]),
        "groundedness": _rate([not r["unsupported_numbers"] for r in answered]),
        "judge_groundedness": _rate([r["judge_supported"] for r in answered]) if judged else None,
        "abstention_accuracy": _rate([r["status"] == "not_found" for r in unans]),
        "false_abstention_rate": _rate([r["status"] == "not_found" for r in ans]),
        "hallucination_rate": _rate([r["hallucinated"] for r in results]),
        "follow_up_accuracy": _rate([c["pass"] for c in conv_results]),
        "avg_latency_ms": int(sum(r["latency_ms"] for r in results) / max(1, len(results))),
    }
    by_type: dict[str, dict] = {}
    for r in results:
        t = by_type.setdefault(r["type"], {"n": 0, "pass": 0})
        t["n"] += 1
        t["pass"] += r["pass"]
    return {
        "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "model": model,
        "n_questions": len(results),
        "metrics": metrics,
        "by_type": by_type,
        "results": [{k: r[k] for k in ("id", "type", "question", "expected", "actual", "status", "pass", "failure", "cited")}
                    for r in results],
        "conversations": conv_results,
    }


def write_markdown(s: dict) -> None:
    m = s["metrics"]
    lines = ["# Answer evaluation", "", f"Generated {s['generated_at']} with `{s['model']}` on {s['n_questions']} questions "
             f"+ {len(s['conversations'])} follow-up conversations.", "", "| Metric | Value |", "|---|---|"]
    for k, v in m.items():
        if v is None:
            continue
        lines.append(f"| {k.replace('_', ' ')} | {v if isinstance(v, int) and k.endswith('ms') else f'{v * 100:.1f}%'} |")
    lines += ["", "| Question type | n | Correct |", "|---|---|---|"]
    for t, v in sorted(s["by_type"].items()):
        lines.append(f"| {t} | {v['n']} | {v['pass']}/{v['n']} |")
    lines += ["", "| Test | Expected | Actual | Status |", "|---|---|---|---|"]
    for r in s["results"]:
        actual = r["actual"].replace("\n", " ").replace("|", "/")
        lines.append(f"| {r['id']} | {r['expected']} | {actual} | {'Pass' if r['pass'] else 'Fail: ' + (r['failure'] or '')} |")
    lines += ["", "## Follow-up conversations", ""]
    for c in s["conversations"]:
        lines.append(f"- **{c['id']}** - {'Pass' if c['pass'] else 'Fail'}")
        for t in c["turns"]:
            lines.append(f"  - Q: {t['question']} -> searched as: *{t['standalone_question']}*")
            lines.append(f"    A: {t['answer'].replace(chr(10), ' ')}")
    (RESULTS_DIR / "answer_report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
