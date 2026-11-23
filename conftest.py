"""Configure disposable storage and offline test execution before collection."""

import atexit
import os
from pathlib import Path
import sys
import tempfile

import httpx
import pytest
import requests


# A plugin importing the engine before this conftest is unsafe: do not silently
# reuse or rebind an engine that might already point at application data.
if "backend.app.database" in sys.modules:
    raise pytest.UsageError("Application database imported before pytest isolation")

_patches = pytest.MonkeyPatch()
_storage = tempfile.TemporaryDirectory(prefix="placementpilot-pytest-")
_database_path = Path(_storage.name) / "tests.db"


def _cleanup():
    database = sys.modules.get("backend.app.database")
    if database is not None:
        from sqlalchemy.orm import close_all_sessions

        close_all_sessions()
        database.engine.dispose()
    try:
        _storage.cleanup()
    finally:
        _patches.undo()


atexit.register(_cleanup)

from backend.app.core.config import Settings, get_settings

# Ignore both developer environment settings and the real .env, including when
# a test directly constructs Settings instead of calling the cached dependency.
_setting_names = {name.casefold() for name in Settings.model_fields}
for _name in list(os.environ):
    if _name.casefold() in _setting_names:
        _patches.delenv(_name)
_patches.setitem(Settings.model_config, "env_file", None)
for _name, _value in {
    "DATABASE_URL": f"sqlite:///{_database_path.as_posix()}",
    "JWT_SECRET_KEY": "synthetic-pytest-jwt-secret-at-least-32-characters",
    "RESEARCHER_API_KEY": "test-researcher-key",
    "CATALOG_ADMIN_API_KEY": "synthetic-catalog-test-key",
    "GROQ_API_KEY": "",
    "GROQ_MODEL": "",
    "HF_TOKEN": "",
    "HUGGING_FACE_HUB_TOKEN": "",
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "BACKEND_URL": "http://testserver",
}.items():
    _patches.setenv(_name, _value)
get_settings.cache_clear()


def _blocked_network(*args, **kwargs):
    raise AssertionError("Live HTTP access is disabled during tests; use a mock transport")


async def _blocked_async_network(*args, **kwargs):
    _blocked_network()


# Block real transports, not HTTPX's in-process ASGI/TestClient or mock transports.
# This also stops frontend API clients from contacting a running developer API.
_patches.setattr(requests.sessions.Session, "request", _blocked_network)
_patches.setattr(httpx.HTTPTransport, "handle_request", _blocked_network)
_patches.setattr(httpx.AsyncHTTPTransport, "handle_async_request", _blocked_async_network)

from backend.app.services import embeddings, groq_ai


def _blocked_model_load(*args, **kwargs):
    raise AssertionError("Real embedding model loading is disabled during tests; mock the loader")


_patches.setattr(embeddings, "_load_embedding_model", _blocked_model_load)


@pytest.fixture(scope="session")
def isolated_database_path():
    return _database_path


@pytest.fixture(autouse=True)
def isolated_test_state():
    from backend.app.database import engine, init_db
    from backend.app.models import Base
    from backend.app.services.rate_limit import ai_rate_limiter
    from sqlalchemy.orm import close_all_sessions

    assert Path(engine.url.database).resolve() == _database_path.resolve()
    get_settings.cache_clear()
    groq_ai.get_groq_service.cache_clear()
    embeddings.get_embedding_service.cache_clear()
    ai_rate_limiter._requests.clear()
    Base.metadata.drop_all(engine)
    init_db()
    try:
        yield
    finally:
        close_all_sessions()
        engine.dispose()
        get_settings.cache_clear()
        groq_ai.get_groq_service.cache_clear()
        embeddings.get_embedding_service.cache_clear()


def pytest_unconfigure(config):
    _cleanup()
    atexit.unregister(_cleanup)
