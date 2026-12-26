import { useState } from "react";
import AnswerText from "./AnswerText.jsx";
import SourceReferences from "./SourceReferences.jsx";

const STATUS = {
  answered: { label: "Answered from the knowledge base", tone: "good", icon: "✓" },
  partial: { label: "Partially answered", tone: "warn", icon: "◐" },
  not_found: { label: "Not found in the knowledge base", tone: "info", icon: "i" },
  llm_unavailable: { label: "AI service unavailable — showing sources", tone: "warn", icon: "!" },
};

export default function ChatMessage({ message }) {
  const [highlighted, setHighlighted] = useState(null);

  if (message.role === "user") {
    return (
      <div className="message user">
        <div className="bubble user-bubble">{message.content}</div>
      </div>
    );
  }

  const r = message.response;
  if (!r) {
    return (
      <div className="message assistant">
        <div className="avatar assistant-avatar" aria-hidden="true">F</div>
        <div className="bubble">
          <AnswerText text={message.content} onCite={() => {}} />
        </div>
      </div>
    );
  }

  const status = STATUS[r.status] || STATUS.answered;
  const onCite = (n) => {
    setHighlighted(n);
    document.getElementById(`src-${n}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    window.setTimeout(() => setHighlighted(null), 1600);
  };
  const rewritten = r.standalone_question && r.standalone_question.trim() !== message.question?.trim();

  return (
    <div className="message assistant">
      <div className="avatar assistant-avatar" aria-hidden="true">F</div>
      <div className="bubble">
        <div className="message-head">
          <span className="assistant-name">FinBase Assistant</span>
          <span className={`status-badge tone-${status.tone}`}>
            <span className="status-icon" aria-hidden="true">{status.icon}</span>
            {status.label}
          </span>
          {r.cached && <span className="muted small">cached</span>}
        </div>
        {rewritten && (
          <div className="rewrite-note" title="Your follow-up was rewritten using the conversation so the right policy is searched">
            Interpreted as: “{r.standalone_question}”
          </div>
        )}
        <AnswerText text={r.answer} onCite={onCite} sources={r.sources} />
        {r.warnings?.map((w) => (
          <div key={w} className="warning-note" role="note">
            <span aria-hidden="true">⚠</span> {w}
          </div>
        ))}
        <SourceReferences sources={r.sources} highlightedRef={highlighted} />
        <div className="message-foot muted small">
          {r.confidence != null && <span>Retrieval confidence {Math.round(r.confidence * 100)}%</span>}
          <span>{(r.latency_ms / 1000).toFixed(1)}s</span>
          {!r.grounded && <span className="warn-text">Contains unverified figures</span>}
        </div>
      </div>
    </div>
  );
}
