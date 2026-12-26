import os

# Tests never call the real LLM: the key is blanked (env vars override .env)
# and API tests swap in a fake LLM.
os.environ["GEMINI_API_KEY"] = ""

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.services.document_loader import load_all  # noqa: E402
from app.services.preprocessing import parse_document  # noqa: E402


@pytest.fixture(scope="session")
def docs():
    return load_all(get_settings().data_dir)


@pytest.fixture(scope="session")
def parsed(docs):
    return {d.source: parse_document(d) for d in docs}


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return get_settings().data_dir
