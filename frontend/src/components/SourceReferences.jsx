import { useState } from "react";
import { documentUrl } from "../services/api.js";

const TYPE_LABEL = { faq: "FAQ", table: "Table", text: "Policy text", overview: "Document overview" };

function SourceCard({ source, highlighted }) {
  const [open, setOpen] = useState(false);
  const faqIds = source.faq_ids ? source.faq_ids.split(", ") : [];
  const clauses = source.clause_refs ? source.clause_refs.split(", ") : [];
  const pages = source.page === source.page_end ? `Page ${source.page}` : `Pages ${source.page}–${source.page_end}`;
  const pct = Math.round(source.relevance * 100);

  return (
    <li id={`src-${source.ref}`} className={`source-card ${highlighted ? "is-highlighted" : ""}`}>
      <div className="source-top">
        <span className="source-ref" aria-label={`Source ${source.ref}`}>{source.ref}</span>
        <div className="source-main">
          <div className="source-doc">
            <span className={`category-swatch cat-${source.category}`} aria-hidden="true" />
            <span className="source-file">{source.document}</span>
            <span className="source-sep">·</span>
            <span className="source-cat">{source.category_label}</span>
          </div>
          <div className="source-section">
            {source.section}
            {source.subsection && <span className="source-subsection"> › {source.subsection}</span>}
          </div>
          <div className="source-meta">
            <span className="chip">{TYPE_LABEL[source.chunk_type] || source.chunk_type}</span>
            <span>{pages}</span>
            {faqIds.length > 0 && (
              <span title={source.faq_ids}>
                {faqIds[0]}
                {faqIds.length > 1 && ` (+${faqIds.length - 1} identical copies)`}
              </span>
            )}
            <span className="relevance" title="Reranker relevance of this passage to your question">
              <span className="relevance-track" aria-hidden="true">
                <span className="relevance-fill" style={{ width: `${pct}%` }} />
              </span>
              Relevance {pct}%
            </span>
          </div>
        </div>
      </div>
      <div className="source-actions">
        <button className="link-button" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
          {open ? "Hide excerpt" : "Show excerpt"}
        </button>
        <a className="link-button" href={documentUrl(source.document, source.page)} target="_blank" rel="noreferrer">
          Open PDF at {pages.toLowerCase()}
        </a>
      </div>
      {open && (
        <div className="source-excerpt">
          <pre>{source.snippet}</pre>
          {clauses.length > 0 && (
            <p className="source-clauses">
              <span>Policy references:</span> {clauses.join(", ")}
            </p>
          )}
          <p className="source-doc-meta">
            {source.document_title} · {source.doc_code} · effective {source.effective_date}
          </p>
        </div>
      )}
    </li>
  );
}

export default function SourceReferences({ sources, highlightedRef }) {
  if (!sources || sources.length === 0) return null;
  return (
    <div className="sources">
      <div className="sources-title">Sources</div>
      <ul className="source-list">
        {sources.map((s) => (
          <SourceCard key={s.ref} source={s} highlighted={highlightedRef === s.ref} />
        ))}
      </ul>
    </div>
  );
}
