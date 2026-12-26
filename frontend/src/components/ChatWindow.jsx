import { useEffect, useRef } from "react";
import ChatMessage from "./ChatMessage.jsx";
import ErrorMessage from "./ErrorMessage.jsx";
import LoadingIndicator from "./LoadingIndicator.jsx";
import SuggestedQuestions from "./SuggestedQuestions.jsx";

export default function ChatWindow({ messages, loading, error, onRetry, onAsk }) {
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, loading, error]);

  return (
    <div className="chat-window" aria-live="polite">
      {messages.length === 0 ? (
        <div className="welcome">
          <div className="avatar assistant-avatar large" aria-hidden="true">F</div>
          <h1>How can we help you?</h1>
          <p>
            Ask about FinBase fixed deposits, UPI payments, credit cards, savings accounts, personal loans or KYC.
            Every answer links to the policy document it came from.
          </p>
          <div className="welcome-label">Try one of these</div>
          <SuggestedQuestions onAsk={onAsk} disabled={loading} />
        </div>
      ) : (
        messages.map((m) => <ChatMessage key={m.id} message={m} />)
      )}
      {loading && <LoadingIndicator />}
      {error && <ErrorMessage message={error} onRetry={onRetry} />}
      <div ref={endRef} />
    </div>
  );
}
