// Thin REST client for the FastAPI backend.
export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new Error("Can't reach the FinBase assistant service. Check your connection and try again.");
  }
  let body = null;
  try {
    body = await res.json();
  } catch {
    /* non-JSON error page */
  }
  if (!res.ok) {
    const detail = body && typeof body.detail === "string" ? body.detail : null;
    throw new Error(detail || `The service returned an error (${res.status}). Please try again.`);
  }
  return body;
}

export function askQuestion(question, conversationId) {
  return request("/api/chat", {
    method: "POST",
    body: JSON.stringify({ question, conversation_id: conversationId }),
  });
}

export function resetConversation(conversationId) {
  return request(`/api/chat/${encodeURIComponent(conversationId)}`, { method: "DELETE" }).catch(() => null);
}

export function getHealth() {
  return request("/api/health");
}

export function getEvaluation() {
  return request("/api/evaluation");
}

export function documentUrl(filename, page) {
  return `${API_URL}/api/documents/${encodeURIComponent(filename)}${page ? `#page=${page}` : ""}`;
}
