import { useEffect, useState } from "react";
import ErrorMessage from "../components/ErrorMessage.jsx";
import { getEvaluation } from "../services/api.js";

const pct = (v) => (v == null ? "—" : `${(v * 100).toFixed(1)}%`);
const num = (v) => (v == null ? "—" : v.toFixed(3));

function Tile({ label, value, note }) {
  return (
    <div className="tile">
      <div className="tile-label">{label}</div>
      <div className="tile-value">{value}</div>
      {note && <div className="tile-note">{note}</div>}
    </div>
  );
}

function Bar({ value }) {
  return (
    <span className="metric-bar" aria-hidden="true">
      <span style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
    </span>
  );
}

function PassFail({ pass }) {
  return pass ? (
    <span className="status-badge tone-good"><span className="status-icon" aria-hidden="true">✓</span>Pass</span>
  ) : (
    <span className="status-badge tone-bad"><span className="status-icon" aria-hidden="true">✕</span>Fail</span>
  );
}

function RetrievalSection({ r }) {
  const p = r.production;
  return (
    <section className="eval-section">
      <h2>Retrieval quality</h2>
      <p className="muted">
        {p.n_questions} answerable questions, top-{r.k} chunks sent to the LLM. Relevance is judged against hand-labelled
        evidence sections. Generated {r.generated_at}.
      </p>
      <div className="tiles">
        <Tile label={`Hit@${r.k}`} value={pct(p["hit@k"])} note="≥1 relevant chunk retrieved" />
        <Tile label={`Recall@${r.k}`} value={pct(p["recall@k"])} note="evidence groups covered" />
        <Tile label={`Precision@${r.k}`} value={pct(p["precision@k"])} note="retrieved chunks that are relevant" />
        <Tile label="MRR@10" value={num(p["mrr@10"])} note="rank of first relevant chunk" />
      </div>
      <h3>Configuration experiments</h3>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Experiment</th><th>Configuration</th><th>K</th><th>Hit@K</th><th>Precision@K</th>
              <th>Recall@K</th><th>MRR@10</th><th>ms / query</th>
            </tr>
          </thead>
          <tbody>
            {r.experiments.map((e, i) => (
              <tr key={i} className={e.group === "production" ? "is-production" : ""}>
                <td>{e.group}</td>
                <td>{e.config}</td>
                <td className="num">{e.k}</td>
                <td className="num">{num(e["hit@k"])}</td>
                <td className="num">{num(e["precision@k"])}</td>
                <td className="num"><Bar value={e["recall@k"]} />{num(e["recall@k"])}</td>
                <td className="num">{num(e["mrr@10"])}</td>
                <td className="num">{e.ms_per_query}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>Abstention gate (reranker score threshold)</h3>
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Threshold</th><th>Answerable questions keeping evidence</th><th>Unanswerable rejected before the LLM</th></tr>
          </thead>
          <tbody>
            {r.abstention_sweep.map((row) => (
              <tr key={row.threshold} className={row.threshold === r.rerank_min_score ? "is-production" : ""}>
                <td className="num">{row.threshold}{row.threshold === r.rerank_min_score ? " (used)" : ""}</td>
                <td className="num">{row.answerable_with_evidence_kept}</td>
                <td className="num">{row.unanswerable_rejected_by_gate}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function AnswerSection({ a }) {
  const m = a.metrics;
  return (
    <section className="eval-section">
      <h2>Answer quality</h2>
      <p className="muted">
        {a.n_questions} questions + {a.conversations?.length || 0} follow-up conversations, generated with {a.model} on {a.generated_at}.
      </p>
      <div className="tiles">
        <Tile label="Answer correctness" value={pct(m.answer_correctness)} note="right status + all key facts" />
        <Tile label="Citation accuracy" value={pct(m.citation_accuracy)} note="a cited passage is a labelled evidence section" />
        <Tile label="Groundedness" value={pct(m.groundedness)} note={m.judge_groundedness != null ? `numeric check · LLM judge ${pct(m.judge_groundedness)}` : "every figure found in the sources"} />
        <Tile label="Abstention accuracy" value={pct(m.abstention_accuracy)} note="unanswerable questions declined" />
        <Tile label="Hallucination rate" value={pct(m.hallucination_rate)} note="answers with unsupported claims" />
        <Tile label="Follow-up accuracy" value={pct(m.follow_up_accuracy)} note="multi-turn questions resolved" />
      </div>
      <h3>Per-question results</h3>
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Test</th><th>Type</th><th>Expected</th><th>Actual answer</th><th>Cited</th><th>Status</th></tr>
          </thead>
          <tbody>
            {a.results.map((r) => (
              <tr key={r.id}>
                <td>{r.id}</td>
                <td>{r.type}</td>
                <td className="cell-text">{r.expected}</td>
                <td className="cell-text">{r.actual}</td>
                <td className="cell-text small">{r.cited.join(", ") || "—"}</td>
                <td><PassFail pass={r.pass} />{r.failure && <div className="small muted">{r.failure}</div>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function EvaluationPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getEvaluation().then(setData).catch((e) => setError(e.message));
  }, []);

  return (
    <main className="eval-page">
      <div className="eval-intro">
        <h1>RAG evaluation dashboard</h1>
        <p className="muted">
          Offline evaluation of the retrieval pipeline and the generated answers on a hand-written test set built from the six
          FinBase PDFs. Reproduce with <code>python -m app.evaluation.evaluate_retrieval</code> and{" "}
          <code>python -m app.evaluation.evaluate_answers</code>.
        </p>
      </div>
      {error && <ErrorMessage message={error} />}
      {!data && !error && <p className="muted">Loading evaluation results…</p>}
      {data?.retrieval && <RetrievalSection r={data.retrieval} />}
      {data?.answer && <AnswerSection a={data.answer} />}
    </main>
  );
}
