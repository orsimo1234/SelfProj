"""Shared pytest fixtures using isolated temporary SQLite databases."""

from collections.abc import Iterator
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.config import settings
from app.main import app
from scripts.seed_db import seed_database


@pytest.fixture
def seeded_db_path(tmp_path: Path) -> Path:
    """Create a fresh seeded SQLite DB inside tmp_path so tests never touch local data."""
    db_file = tmp_path / "moovit_test.db"
    seed_database(db_file)
    return db_file


@pytest.fixture
def api_client(
    seeded_db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    """Yield a FastAPI TestClient wired to the isolated seeded temporary database."""
    monkeypatch.setattr(settings, "db_path", str(seeded_db_path))
    # Keep automated tests offline and deterministic; geocoding HTTP is tested via MockTransport.
    monkeypatch.setattr(settings, "geocoding_enabled", False)
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
