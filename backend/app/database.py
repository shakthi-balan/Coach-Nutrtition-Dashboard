"""Database wiring: async engine, session factory, and the declarative Base.

Everything is async (SQLAlchemy 2.0 style) so the same code path works for
aiosqlite in dev and asyncpg in production with only the DATABASE_URL changing.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# The engine manages the connection pool. `echo=False` keeps logs quiet; flip to
# True temporarily if you want to see the SQL being run.
engine = create_async_engine(settings.async_database_url, echo=False, future=True)

# Session factory. `expire_on_commit=False` lets us keep using objects after commit
# (handy in request handlers and tests).
SessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


class Base(DeclarativeBase):
    """Parent class for all ORM models. M0 has no tables yet — models arrive in M1."""


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields a DB session and always closes it.

    Use it in endpoints as `session: AsyncSession = Depends(get_session)`.
    """
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    """Create tables for any registered models.

    M0 ships with no models, so this is effectively a connectivity check that also
    future-proofs startup. From M1 onward, Alembic migrations take over schema
    management and this stays as a convenience for local/test setup.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
