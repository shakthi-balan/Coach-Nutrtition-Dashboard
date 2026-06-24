"""FastAPI application entrypoint.

Registers all routers and wires up the DB on startup. The lifespan calls
create_all so the app is self-seeding in dev without needing manual migration.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal, init_db

# Import models so Base.metadata is populated before create_all runs.
import app.models  # noqa: F401

from app.routers import auth, clients, plans, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(clients.router)
app.include_router(plans.router)
app.include_router(users.router)


@app.get("/health")
async def health() -> dict:
    """Liveness + DB connectivity check."""
    db_status = "ok"
    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    return {"status": "ok", "app": settings.APP_NAME, "db": db_status}
