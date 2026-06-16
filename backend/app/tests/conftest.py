"""
Test configuration — use isolated SQLite DB (no PostgreSQL required).
"""

import asyncio
import os
from pathlib import Path

import pytest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_earthlink_platform.db"
os.environ["REQUIRE_POSTGRES"] = "false"
os.environ["ENV"] = "development"

_TEST_DB = Path(__file__).resolve().parents[2] / "test_earthlink_platform.db"


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create SQLite schema once per test session."""
    if _TEST_DB.exists():
        _TEST_DB.unlink()

    async def _init():
        from app.database import init_db
        from app.core.startup_tasks import run_schema_migrations

        await init_db()
        await run_schema_migrations()

    asyncio.run(_init())
    yield

    async def _teardown():
        from app.database import engine

        await engine.dispose()

    asyncio.run(_teardown())
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(_TEST_DB) + suffix)
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass


@pytest.fixture(autouse=True)
def use_mock_redis(monkeypatch):
    """Skip ARQ worker during API tests."""
    monkeypatch.setattr("app.redis_client._using_mock", True)
