# Backend image - works on Hugging Face Spaces (Docker SDK), Render (Docker) or any container host.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=7860
RUN useradd -m -u 1000 appuser
WORKDIR /app

COPY --chown=appuser requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=appuser . .
USER appuser

# Build the vector index and download the embedding/reranker models at build
# time, so the container starts fast and needs no network for models.
RUN python -m app.ingest --force

EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
