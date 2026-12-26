export default function LoadingIndicator() {
  return (
    <div className="message assistant" role="status" aria-live="polite">
      <div className="avatar assistant-avatar" aria-hidden="true">F</div>
      <div className="bubble loading-bubble">
        <span className="typing" aria-hidden="true"><i /><i /><i /></span>
        <span className="loading-text">Searching FinBase policies…</span>
      </div>
    </div>
  );
}
