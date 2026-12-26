"""Step 5 - Persistent vector store (ChromaDB) with incremental indexing.

Indexing is idempotent: a manifest records the SHA-256 of every source PDF and
the pipeline configuration that produced the index.

* Nothing changed                 -> nothing is re-embedded (fast startup).
* A PDF changed / was added        -> only that document's chunks are replaced.
* A PDF was removed                -> its chunks are deleted.
* Chunking / embedding config changed -> full rebuild (old vectors are incompatible).
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import Settings, get_settings
from app.services.chunking import Chunk, chunk_document
from app.services.document_loader import file_sha256, load_pdf
from app.services.embeddings import Embedder, get_embedder
from app.services.preprocessing import parse_document

log = logging.getLogger(__name__)

# Bump when parsing/chunking code changes in a way that alters chunk output.
PIPELINE_VERSION = "1.0"


@dataclass
class IndexReport:
    action: str                 # "unchanged" | "incremental" | "rebuilt"
    added_files: list[str]
    removed_files: list[str]
    chunk_count: int
    seconds: float


class VectorStore:
    def __init__(self, settings: Settings | None = None, embedder: Embedder | None = None,
                 persist: bool = True, collection_name: str | None = None):
        self.settings = settings or get_settings()
        self.embedder = embedder or get_embedder(self.settings.embedding_model)
        chroma_settings = ChromaSettings(anonymized_telemetry=False)
        if persist:
            self.settings.vector_db_path.mkdir(parents=True, exist_ok=True)
            self.client = chromadb.PersistentClient(path=str(self.settings.vector_db_path), settings=chroma_settings)
        else:
            self.client = chromadb.EphemeralClient(settings=chroma_settings)
        self.collection_name = collection_name or self.settings.collection_name
        self.collection = self._get_collection()
        self.manifest_path: Path = self.settings.vector_db_path / "manifest.json"

    # ------------------------------------------------------------ basics --

    def _get_collection(self):
        return self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def reset(self) -> None:
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:  # noqa: BLE001 - collection may not exist yet
            pass
        self.collection = self._get_collection()

    def count(self) -> int:
        return self.collection.count()

    def add_chunks(self, chunks: list[Chunk], batch: int = 128) -> None:
        for i in range(0, len(chunks), batch):
            part = chunks[i: i + batch]
            vectors = self.embedder.embed_documents([c.text for c in part])
            self.collection.upsert(
                ids=[c.id for c in part],
                documents=[c.text for c in part],
                embeddings=vectors.tolist(),
                metadatas=[c.metadata for c in part],
            )

    def delete_source(self, source: str) -> None:
        self.collection.delete(where={"source": source})

    def all_records(self) -> list[dict]:
        res = self.collection.get(include=["documents", "metadatas"])
        return [
            {"id": i, "text": d, "metadata": m}
            for i, d, m in zip(res["ids"], res["documents"], res["metadatas"])
        ]

    def query(self, vector, n: int, where: dict | None = None) -> list[tuple[str, float]]:
        res = self.collection.query(
            query_embeddings=[list(map(float, vector))],
            n_results=max(1, min(n, self.count())),
            where=where,
            include=["distances"],
        )
        # Chroma returns cosine *distance* (0 = identical); convert to similarity.
        return [(cid, 1.0 - dist) for cid, dist in zip(res["ids"][0], res["distances"][0])]

    # --------------------------------------------------------- indexing --

    def _config_signature(self) -> dict:
        s = self.settings
        return {
            "pipeline_version": PIPELINE_VERSION,
            "embedding_model": s.embedding_model,
            "chunk_size": s.chunk_size,
            "chunk_overlap": s.chunk_overlap,
        }

    def _read_manifest(self) -> dict | None:
        if self.manifest_path.exists():
            try:
                return json.loads(self.manifest_path.read_text())
            except json.JSONDecodeError:
                return None
        return None

    def ensure_index(self, data_dir: Path | None = None, force: bool = False) -> IndexReport:
        t0 = time.time()
        data_dir = data_dir or self.settings.data_dir
        pdfs = {p.name: p for p in sorted(data_dir.glob("*.pdf"))}
        if not pdfs:
            raise FileNotFoundError(f"No PDF documents found in {data_dir}")
        hashes = {name: file_sha256(p) for name, p in pdfs.items()}

        manifest = self._read_manifest()
        signature = self._config_signature()
        full_rebuild = force or manifest is None or manifest.get("config") != signature or self.count() == 0

        if full_rebuild:
            self.reset()
            to_index, removed = list(pdfs), []
            action = "rebuilt"
        else:
            old = manifest.get("files", {})
            to_index = [n for n, h in hashes.items() if old.get(n) != h]
            removed = [n for n in old if n not in hashes]
            action = "incremental" if (to_index or removed) else "unchanged"

        for name in removed + [n for n in to_index if not full_rebuild]:
            self.delete_source(name)
        for name in to_index:
            chunks = chunk_document(parse_document(load_pdf(pdfs[name])),
                                    self.settings.chunk_size, self.settings.chunk_overlap)
            self.add_chunks(chunks)
            log.info("Indexed %s: %d chunks", name, len(chunks))

        if action == "unchanged":
            return IndexReport(action, [], [], self.count(), round(time.time() - t0, 2))
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        self.manifest_path.write_text(json.dumps({
            "config": signature,
            "files": hashes,
            "chunk_count": self.count(),
            "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }, indent=2))
        return IndexReport(action, to_index, removed, self.count(), round(time.time() - t0, 2))
