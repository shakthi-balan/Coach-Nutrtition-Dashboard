"""Shared pytest fixtures.

Uses an in-memory SQLite DB (one per test via StaticPool) so tests are fully
isolated and never touch dev.db. The get_session dependency is overridden so
all route-level DB calls use the test session automatically.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 — ensures all tables are registered on Base.metadata
from app.core.security import hash_password
from app.database import Base, get_session
from app.main import app
from app.models.client import Client, CoachAssignment
from app.models.user import User

_TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine(
        _TEST_DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncClient:
    async def _override():
        yield db_session

    app.dependency_overrides[get_session] = _override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_user(db_session: AsyncSession) -> User:
    user = User(
        email="admin@test.com",
        hashed_password=hash_password("testpass"),
        name="Test Admin",
        role="admin",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def coach_user(db_session: AsyncSession) -> User:
    user = User(
        email="coach@test.com",
        hashed_password=hash_password("testpass"),
        name="Test Coach",
        role="junior",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def sample_client(db_session: AsyncSession) -> Client:
    c = Client(
        first_name="Test",
        last_name="Client",
        email="testclient@example.com",
        height_cm=170.0,
        weight_kg=70.0,
        diet_type="no restriction",
        meals_per_day=3,
        goal="fat loss",
    )
    db_session.add(c)
    await db_session.commit()
    await db_session.refresh(c)
    return c
