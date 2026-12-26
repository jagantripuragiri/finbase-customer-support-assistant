"""Step 4 - Embeddings and reranker models.

Both run locally on CPU through ``fastembed`` (ONNX Runtime): the same
all-MiniLM-L6-v2 weights as sentence-transformers but without a ~2 GB PyTorch
install, which keeps the deployed service inside a 512 MB free-tier instance.
Models are loaded once per process and cached on disk.
"""

from __future__ import annotations

import threading
from functools import lru_cache

import numpy as np

from app.config import get_settings

_lock = threading.Lock()


class Embedder:
    def __init__(self, model_name: str, cache_dir: str):
        from fastembed import TextEmbedding

        self.model_name = model_name
        self._model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)
        self.dim = len(next(iter(self._model.embed(["dimension probe"]))))

    def embed_documents(self, texts: list[str], batch_size: int = 64) -> np.ndarray:
        with _lock:
            vecs = list(self._model.passage_embed(texts, batch_size=batch_size))
        return _normalize(np.asarray(vecs, dtype=np.float32))

    def embed_query(self, text: str) -> np.ndarray:
        # query_embed applies model-specific query prefixes (e.g. for BGE models).
        with _lock:
            vec = next(iter(self._model.query_embed(text)))
        return _normalize(np.asarray([vec], dtype=np.float32))[0]


class Reranker:
    """Cross-encoder: scores (query, passage) pairs jointly. Much more precise
    than bi-encoder similarity, so it is used to re-order the candidate pool and
    as the main relevance gate for abstention."""

    def __init__(self, model_name: str, cache_dir: str):
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self.model_name = model_name
        self._model = TextCrossEncoder(model_name=model_name, cache_dir=cache_dir)

    def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        with _lock:
            return [float(s) for s in self._model.rerank(query, passages, batch_size=32)]


def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return m / norms


@lru_cache(maxsize=4)
def get_embedder(model_name: str | None = None) -> Embedder:
    s = get_settings()
    return Embedder(model_name or s.embedding_model, str(s.model_cache_dir))


@lru_cache(maxsize=2)
def get_reranker(model_name: str | None = None) -> Reranker:
    s = get_settings()
    return Reranker(model_name or s.reranker_model, str(s.model_cache_dir))
