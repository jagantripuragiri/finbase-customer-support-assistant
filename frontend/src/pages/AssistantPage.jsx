import { useCallback, useEffect, useState } from "react";
import ChatInput from "../components/ChatInput.jsx";
import ChatWindow from "../components/ChatWindow.jsx";
import { CategoryList } from "../components/SuggestedQuestions.jsx";
import { askQuestion, resetConversation } from "../services/api.js";

const STORE_KEY = "finbase-chat-v1";
const newId = () =>
  (window.crypto?.randomUUID ? window.crypto.randomUUID() : `${Date.now()}-${Math.random()}`).replace(/-/g, "");

function loadSession() {
  try {
    const raw = window.sessionStorage.getItem(STORE_KEY);
    if (raw) return JSON.parse(raw);
  } catch {
    /* storage unavailable */
  }
  return { conversationId: newId(), messages: [] };
}

export default function AssistantPage() {
  const [session, setSession] = useState(loadSession);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [lastQuestion, setLastQuestion] = useState("");

  useEffect(() => {
    try {
      window.sessionStorage.setItem(STORE_KEY, JSON.stringify(session));
    } catch {
      /* ignore */
    }
  }, [session]);

  const send = useCallback(
    async (question, { retry = false } = {}) => {
      if (loading) return;
      setError("");
      setLastQuestion(question);
      if (!retry) {
        setSession((s) => ({
          ...s,
          messages: [...s.messages, { id: newId(), role: "user", content: question }],
        }));
      }
      setLoading(true);
      try {
        const res = await askQuestion(question, session.conversationId);
        setSession((s) => ({
          ...s,
          messages: [...s.messages, { id: newId(), role: "assistant", question, content: res.answer, response: res }],
        }));
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    },
    [loading, session.conversationId]
  );

  const reset = () => {
    resetConversation(session.conversationId);
    setError("");
    setSession({ conversationId: newId(), messages: [] });
  };

  return (
    <main className="assistant-layout">
      <aside className="sidebar">
        <button className="new-chat" onClick={reset} disabled={loading && session.messages.length === 0}>
          + New conversation
        </button>
        <div className="sidebar-title">Browse by product</div>
        <CategoryList onAsk={(q) => send(q)} disabled={loading} />
        <p className="sidebar-note muted small">
          Knowledge base: 6 official FinBase policy documents, effective October 1, 2026.
        </p>
      </aside>
      <section className="chat-panel">
        <div className="chat-panel-head">
          <span className="muted small">
            {session.messages.length ? "Follow-up questions use this conversation's context" : "New conversation"}
          </span>
          {session.messages.length > 0 && (
            <button className="link-button" onClick={reset}>
              Reset conversation
            </button>
          )}
        </div>
        <ChatWindow
          messages={session.messages}
          loading={loading}
          error={error}
          onRetry={lastQuestion ? () => send(lastQuestion, { retry: true }) : null}
          onAsk={(q) => send(q)}
        />
        <ChatInput onSend={(q) => send(q)} disabled={loading} />
      </section>
    </main>
  );
}
