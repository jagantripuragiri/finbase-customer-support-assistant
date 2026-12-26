import { useEffect, useState } from "react";
import Header from "./components/Header.jsx";
import AssistantPage from "./pages/AssistantPage.jsx";
import EvaluationPage from "./pages/EvaluationPage.jsx";
import { getHealth } from "./services/api.js";

function pageFromHash() {
  return window.location.hash === "#evaluation" ? "evaluation" : "assistant";
}

export default function App() {
  const [page, setPage] = useState(pageFromHash);
  const [health, setHealth] = useState(null);

  useEffect(() => {
    const onHash = () => setPage(pageFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth({ status: "offline" }));
  }, []);

  const navigate = (p) => {
    window.location.hash = p === "evaluation" ? "evaluation" : "";
    setPage(p);
  };

  return (
    <div className="app">
      <Header page={page} onNavigate={navigate} health={health} />
      {page === "evaluation" ? <EvaluationPage /> : <AssistantPage />}
    </div>
  );
}
