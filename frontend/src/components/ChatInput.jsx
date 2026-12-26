import { useEffect, useRef, useState } from "react";

const MAX = 1000;

export default function ChatInput({ onSend, disabled }) {
  const [value, setValue] = useState("");
  const [hint, setHint] = useState("");
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [value]);

  useEffect(() => {
    if (!disabled) ref.current?.focus();
  }, [disabled]);

  const submit = () => {
    const q = value.trim();
    if (!q) {
      setHint("Please type a question first.");
      return;
    }
    setHint("");
    onSend(q);
    setValue("");
  };

  return (
    <form
      className="chat-input"
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <div className="input-row">
        <textarea
          ref={ref}
          rows={1}
          value={value}
          maxLength={MAX}
          placeholder="Ask about FDs, UPI, cards, savings, loans or KYC…"
          aria-label="Your question"
          onChange={(e) => {
            setValue(e.target.value);
            if (hint) setHint("");
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              if (!disabled) submit();
            }
          }}
        />
        <button type="submit" className="send-button" disabled={disabled} aria-label="Send question">
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
            <path d="M4 12h14M12 5l7 7-7 7" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </div>
      <div className="input-foot">
        <span className={hint ? "input-hint" : "muted small"}>
          {hint || "Answers come only from official FinBase documents. Enter to send · Shift+Enter for a new line"}
        </span>
        {value.length > MAX * 0.8 && <span className="muted small">{value.length}/{MAX}</span>}
      </div>
    </form>
  );
}
