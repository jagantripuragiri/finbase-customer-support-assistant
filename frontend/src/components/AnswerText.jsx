// Renders the assistant's answer: paragraphs, "- " bullets, **bold**, and
// inline citation markers like [1] or [1, 3] turned into clickable chips.
import { Fragment } from "react";

function renderInline(text, onCite, validRefs) {
  const parts = text.split(/(\[\d+(?:\s*,\s*\d+)*\]|\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    const cite = part.match(/^\[(\d+(?:\s*,\s*\d+)*)\]$/);
    if (cite) {
      const refs = cite[1].split(",").map((n) => parseInt(n.trim(), 10)).filter((n) => validRefs.has(n));
      if (!refs.length) return null;
      return (
        <span key={i} className="cite-group">
          {refs.map((n) => (
            <button key={n} className="cite" onClick={() => onCite(n)} aria-label={`Show source ${n}`}>
              {n}
            </button>
          ))}
        </span>
      );
    }
    const bold = part.match(/^\*\*([^*]+)\*\*$/);
    if (bold) return <strong key={i}>{bold[1]}</strong>;
    return <Fragment key={i}>{part}</Fragment>;
  });
}

export default function AnswerText({ text, onCite, sources = [] }) {
  const validRefs = new Set(sources.map((s) => s.ref));
  // Models sometimes put bullets inline ("as follows: - A ... - B"); split those onto lines.
  const normalized = text
    .replace(/\]\s*,\s*\[/g, ", ") // "[1], [3]" -> "[1, 3]" so chips sit together
    .replace(/:\s+-\s+(?=\S)/g, ":\n- ")
    .replace(/\.\s+-\s+(?=[A-Z₹0-9])/g, ".\n- ");
  const lines = normalized.split("\n").map((l) => l.trim()).filter(Boolean);

  const blocks = [];
  let list = null;
  lines.forEach((line) => {
    const bullet = line.match(/^(?:[-*•]|\d+\.)\s+(.*)$/);
    if (bullet) {
      if (!list) {
        list = [];
        blocks.push({ type: "ul", items: list });
      }
      list.push(bullet[1]);
    } else {
      list = null;
      blocks.push({ type: "p", text: line });
    }
  });

  return (
    <div className="answer-text">
      {blocks.map((b, i) =>
        b.type === "ul" ? (
          <ul key={i}>
            {b.items.map((item, j) => (
              <li key={j}>{renderInline(item, onCite, validRefs)}</li>
            ))}
          </ul>
        ) : (
          <p key={i}>{renderInline(b.text, onCite, validRefs)}</p>
        )
      )}
    </div>
  );
}
