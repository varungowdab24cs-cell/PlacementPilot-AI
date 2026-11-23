"""Exercise isolation in fresh pytest processes, including collection imports."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import httpx
import pytest
import requests

from backend.app.core.config import Settings, get_settings
from backend.app.database import engine
from backend.app.services.embeddings import EmbeddingService


def test_effective_database_and_settings_are_disposable(isolated_database_path):
    assert Path(engine.url.database).resolve() == isolated_database_path.resolve()
    assert isolated_database_path.exists()
    assert isolated_database_path.parent.name.startswith("placementpilot-pytest-")
    assert Settings().database_url == get_settings().database_url
    assert Settings.model_config["env_file"] is None
    assert get_settings().groq_api_key == ""
    assert get_settings().groq_model == ""
    assert get_settings().catalog_admin_api_key == "synthetic-catalog-test-key"


def test_real_http_and_model_loading_are_blocked():
    with pytest.raises(AssertionError, match="Live HTTP access"):
        requests.get("http://127.0.0.1:8000/health")
    with httpx.Client() as client:
        with pytest.raises(AssertionError, match="Live HTTP access"):
            client.get("https://example.invalid")
    with pytest.raises(AssertionError, match="Real embedding model loading"):
        EmbeddingService().embed_text("Synthetic text")
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200))) as client:
        assert client.get("https://example.invalid").status_code == 200


@pytest.mark.parametrize("selection", [[], ["frontend/tests"]], ids=["default", "frontend-only"])
def test_developer_database_and_dotenv_cannot_redirect_pytest(tmp_path, selection):
    sentinel = tmp_path / "sentinel.db"
    with sqlite3.connect(sentinel) as connection:
        connection.execute("CREATE TABLE sentinel (marker TEXT NOT NULL)")
        connection.execute("INSERT INTO sentinel VALUES ('synthetic-preserved-marker')")
    before = hashlib.sha256(sentinel.read_bytes()).hexdigest()

    # Copy only pytest infrastructure into a disposable project. Application
    # imports still use this repository through PYTHONPATH; no production data
    # or real .env is copied. Probes import the engine during collection.
    project = tmp_path / "project"
    project.mkdir()
    repository = Path(__file__).resolve().parents[2]
    shutil.copyfile(repository / "conftest.py", project / "conftest.py")
    shutil.copyfile(repository / "pytest.ini", project / "pytest.ini")
    sentinel_url = f"sqlite:///{sentinel.as_posix()}"
    (project / ".env").write_text(
        f"DATABASE_URL={sentinel_url}\nJWT_SECRET_KEY=invalid\nDEBUG=true\n"
        "MASTERY_ACCURACY_WEIGHT=invalid\nGROQ_API_KEY=synthetic-developer-key\n",
        encoding="utf-8",
    )
    report = tmp_path / "effective-paths.jsonl"
    probe = '''
import json
import os
from pathlib import Path
from sqlalchemy import text
from backend.app.core.config import Settings, get_settings
from backend.app.database import engine

# These assertions run during collection, before autouse fixtures.
assert get_settings().database_url != os.environ["SENTINEL_DATABASE_URL"]
assert Settings().database_url == get_settings().database_url
assert Settings().debug is False
assert Settings().mastery_accuracy_weight == 0.6
assert Settings().groq_api_key == ""

def test_probe(isolated_database_path):
    assert Path(engine.url.database) == isolated_database_path
    assert isolated_database_path.exists()
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE IF NOT EXISTS synthetic_probe (value INTEGER)"))
        connection.execute(text("INSERT INTO synthetic_probe VALUES (1)"))
    with open(os.environ["ISOLATION_REPORT"], "a", encoding="utf-8") as stream:
        stream.write(json.dumps(str(isolated_database_path)) + "\\n")
'''
    for tree in ("backend", "frontend"):
        directory = project / tree / "tests"
        directory.mkdir(parents=True)
        (directory / f"test_{tree}_probe.py").write_text(probe, encoding="utf-8")
    environment = dict(os.environ)
    environment.update(
        DATABASE_URL=sentinel_url,
        JWT_SECRET_KEY="invalid-developer-setting",
        CATALOG_ADMIN_API_KEY="synthetic-developer-catalog-key",
        GROQ_API_KEY="synthetic-developer-provider-key",
        DEBUG="true",
        PYTHONPATH=str(repository),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        ISOLATION_REPORT=str(report),
        SENTINEL_DATABASE_URL=sentinel_url,
    )
    environment.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *selection], cwd=project,
        env=environment, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert hashlib.sha256(sentinel.read_bytes()).hexdigest() == before
    with sqlite3.connect(sentinel) as connection:
        assert connection.execute("SELECT marker FROM sentinel").fetchall() == [
            ("synthetic-preserved-marker",)
        ]
        assert connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [
            ("sentinel",)
        ]
    paths = [Path(json.loads(line)) for line in report.read_text().splitlines()]
    assert len(paths) == (1 if selection else 2)
    assert all(path != sentinel and not path.parent.exists() for path in paths)
