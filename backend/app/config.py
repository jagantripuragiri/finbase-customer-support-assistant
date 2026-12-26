"""Central configuration. Every tunable lives here so evaluation runs and
production use the exact same values, and so they can be overridden with
environment variables (see .env.example)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Static knowledge-base catalogue: the six supplied PDFs and their product
# category. The category is stored on every chunk and powers category routing.
DOCUMENT_CATALOG: dict[str, dict[str, str]] = {
    "sample_1.pdf": {"category": "fixed_deposits_wealth", "label": "Fixed Deposits & Wealth"},
    "sample_2.pdf": {"category": "payments_upi", "label": "Payments, UPI & Refunds"},
    "sample_3.pdf": {"category": "credit_cards", "label": "Credit Cards"},
    "sample_4.pdf": {"category": "savings_banking", "label": "Savings Accounts & Banking"},
    "sample_5.pdf": {"category": "personal_loans", "label": "Personal Loans"},
    "sample_6.pdf": {"category": "kyc_security", "label": "KYC, Compliance & Security"},
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # --- LLM (Google Gemini) ---
    gemini_api_key: str = ""
    llm_model: str = "gemini-3.5-flash-lite"
    # Free-tier quotas are per model (15 requests/min each), so follow-up
    # rewriting, the evaluation judge and rate-limit fallback use a second model.
    rewrite_model: str = "gemini-3.1-flash-lite"
    llm_fallback_model: str = "gemini-3.1-flash-lite"
    llm_max_retry_wait_s: float = 12.0
    llm_temperature: float = 0.0
    llm_timeout_s: float = 45.0

    # --- Paths ---
    data_dir: Path = BACKEND_DIR / "data"
    vector_db_path: Path = BACKEND_DIR / "vector_store"
    model_cache_dir: Path = BACKEND_DIR / "model_cache"
    collection_name: str = "finbase_kb"

    # --- Embeddings / reranker (local ONNX models via fastembed) ---
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    reranker_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"

    # --- Chunking ---
    chunk_size: int = 900
    chunk_overlap: int = 120

    # --- Retrieval ---
    retrieval_mode: str = "hybrid"          # dense | bm25 | hybrid
    use_reranker: bool = True
    # Evaluated: no gain once the cross-encoder reranks, and "filter" hurts
    # cross-document questions -> off by default (see evaluation report).
    category_routing: str = "off"            # off | boost | filter
    candidate_pool: int = 10                 # per retriever, before fusion/rerank (10 = same quality as 20, ~35% faster)
    top_k: int = 4                           # chunks sent to the LLM
    # Relevance gates (see README "Hallucination safeguards").
    # Reranker logits: relevant passages score well above 0, unrelated ones far below.
    rerank_min_score: float = -4.0
    # Used only when the reranker is disabled: cosine similarity floor.
    dense_min_similarity: float = 0.30

    # --- Conversation memory ---
    memory_max_turns: int = 6
    memory_ttl_s: int = 2 * 60 * 60
    memory_max_conversations: int = 2000

    # --- API ---
    frontend_url: str = "http://localhost:5173"
    extra_cors_origins: str = ""             # comma-separated
    cache_size: int = 256
    max_question_chars: int = 1000


@lru_cache
def get_settings() -> Settings:
    return Settings()
