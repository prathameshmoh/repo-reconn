"""
Async SQLAlchemy engine/session management.

The database is used ONLY as a cache/analytics layer. If it is unreachable
(or DATABASE_URL is not set at all), the app must continue to function --
callers should catch exceptions from `get_session` usage and degrade
gracefully rather than raising 500s to the user.
"""
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

logger = logging.getLogger("app.database")

settings = get_settings()


class Base(DeclarativeBase):
    pass


_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None
db_available: bool = False


def _build_engine() -> Optional[AsyncEngine]:
    if not settings.DATABASE_URL:
        logger.warning("DATABASE_URL not set; running without Postgres cache/analytics layer.")
        return None
    try:
        return create_async_engine(settings.DATABASE_URL, pool_pre_ping=True, future=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to create DB engine: %s. Continuing without DB.", exc)
        return None


async def init_db() -> None:
    """Called on app startup. Never raises -- failures just disable DB features."""
    global _engine, _session_factory, db_available
    _engine = _build_engine()
    if _engine is None:
        db_available = False
        return

    try:
        async with _engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        _session_factory = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)
        db_available = True
        logger.info("Database initialized successfully.")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Database unreachable at startup (%s). Search will run without caching/analytics.", exc)
        _engine = None
        _session_factory = None
        db_available = False


async def close_db() -> None:
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None


@asynccontextmanager
async def get_session() -> AsyncIterator[Optional[AsyncSession]]:
    """
    Yields an AsyncSession, or None if the DB is unavailable.
    Callers MUST check for None and skip DB operations gracefully.
    """
    if not db_available or _session_factory is None:
        yield None
        return

    session = _session_factory()
    try:
        yield session
        await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("DB session error, rolling back: %s", exc)
        await session.rollback()
    finally:
        await session.close()
