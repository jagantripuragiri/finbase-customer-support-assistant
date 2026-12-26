"""Build or update the vector index from the PDFs in data/.

Usage:
    python -m app.ingest           # incremental (only changed PDFs are re-embedded)
    python -m app.ingest --force   # full rebuild
"""

import argparse
import logging

from app.config import get_settings
from app.services.vector_store import VectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="rebuild the index from scratch")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    settings = get_settings()
    store = VectorStore(settings)
    report = store.ensure_index(force=args.force)
    print(f"Index {report.action}: {report.chunk_count} chunks "
          f"(re-indexed: {report.added_files or 'none'}, removed: {report.removed_files or 'none'}) "
          f"in {report.seconds}s -> {settings.vector_db_path}")

    # Warm the reranker cache too so the first request (and deploy builds) need no download.
    if settings.use_reranker:
        from app.services.embeddings import get_reranker
        get_reranker()


if __name__ == "__main__":
    main()
