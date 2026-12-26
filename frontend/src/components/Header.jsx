export default function Header({ page, onNavigate, health }) {
  const online = health && health.status === "ok";
  const statusLabel = !health ? "Connecting…" : online ? "Online" : "Offline";

  return (
    <header className="header">
      <div className="header-inner">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">F</span>
          <div>
            <div className="brand-name">
              FinBase Support
              <span className={`status-pill ${online ? "is-online" : health ? "is-offline" : ""}`}>
                <span className="status-dot" aria-hidden="true" />
                {statusLabel}
              </span>
            </div>
            <div className="brand-sub">AI-powered financial assistance · answers cite official FinBase policy</div>
          </div>
        </div>
        <nav className="tabs" aria-label="Main">
          <button className={`tab ${page === "assistant" ? "is-active" : ""}`} onClick={() => onNavigate("assistant")}>
            Assistant
          </button>
          <button className={`tab ${page === "evaluation" ? "is-active" : ""}`} onClick={() => onNavigate("evaluation")}>
            Evaluation
          </button>
        </nav>
      </div>
    </header>
  );
}
