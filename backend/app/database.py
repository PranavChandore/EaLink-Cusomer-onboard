"""
app/database.py
===============
Database connection — supports both PostgreSQL (asyncpg) and SQLite (aiosqlite).
SQLite is used automatically as a fallback when PostgreSQL is unavailable,
enabling zero-infrastructure local development.
"""

import os
from sqlalchemy import event
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from loguru import logger

from .config import settings


def _configure_sqlite_pragmas(eng) -> None:
    """Enable WAL + busy timeout so concurrent async writers don't fail immediately."""

    @event.listens_for(eng.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()


# ─── Determine DB URL ─────────────────────────────────────────────────────────
_raw_url = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://earthlink:earthlink_pass@localhost:5432/earthlink_platform"
)

# Auto-switch to SQLite if PostgreSQL is not configured/available
def _resolve_db_url(url: str) -> str:
    if "postgresql" in url or "postgres" in url:
        # We'll test connectivity at startup; for now use as-is
        return url
    return url

DATABASE_URL = _resolve_db_url(_raw_url)
USING_SQLITE = "sqlite" in DATABASE_URL

if USING_SQLITE:
    logger.info("[DB] Using SQLite (dev mode)")
else:
    logger.info(f"[DB] Using PostgreSQL at {DATABASE_URL.split('@')[-1]}")


# ─── Engine ───────────────────────────────────────────────────────────────────
def _make_engine(url: str):
    if "sqlite" in url:
        eng = create_async_engine(
            url,
            echo=False,
            connect_args={"check_same_thread": False, "timeout": 30},
        )
        _configure_sqlite_pragmas(eng)
        return eng
    return create_async_engine(
        url,
        echo=False,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
    )


engine = _make_engine(DATABASE_URL)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def init_db():
    """Create all tables. Falls back to SQLite if PG unavailable."""
    global engine, AsyncSessionLocal, DATABASE_URL, USING_SQLITE

    try:
        async with engine.begin() as conn:
            from app.models import customer, execution, workflow  # noqa: register models
            await conn.run_sync(Base.metadata.create_all)
        logger.info("[DB] ✅ Database tables initialized")
    except Exception as e:
        if "sqlite" in DATABASE_URL:
            raise
        require_pg = settings.REQUIRE_POSTGRES or settings.ENV.lower() == "production"
        if require_pg:
            raise RuntimeError(
                f"PostgreSQL is required (ENV={settings.ENV}, REQUIRE_POSTGRES={settings.REQUIRE_POSTGRES}) "
                f"but connection failed: {e}"
            ) from e
        logger.warning(f"[DB] PostgreSQL unavailable ({e}) — falling back to SQLite (dev only)")
        # Switch to SQLite
        sqlite_url = "sqlite+aiosqlite:///./earthlink_platform.db"
        DATABASE_URL = sqlite_url
        USING_SQLITE = True
        engine = _make_engine(sqlite_url)
        AsyncSessionLocal = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        async with engine.begin() as conn:
            from app.models import customer, execution, workflow  # noqa
            await conn.run_sync(Base.metadata.create_all)
        logger.info("[DB] ✅ SQLite fallback initialized — data stored in earthlink_platform.db")


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
