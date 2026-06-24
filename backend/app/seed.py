"""Database seed script for development.

Creates one admin and one junior coach, plus three sample clients (two assigned
to the coach). Run from the backend directory:

    python -m app.seed
"""

import asyncio

from app.core.security import hash_password
from app.database import SessionLocal, init_db
from app.models.client import Client, CoachAssignment
from app.models.user import User

# Import models so init_db() creates all tables.
import app.models  # noqa: F401


async def seed() -> None:
    await init_db()

    async with SessionLocal() as session:
        admin = User(
            email="admin@nutrition.app",
            hashed_password=hash_password("admin123"),
            name="Admin User",
            role="admin",
        )
        coach = User(
            email="coach@nutrition.app",
            hashed_password=hash_password("coach123"),
            name="Junior Coach",
            role="junior",
        )
        session.add_all([admin, coach])
        await session.flush()

        clients = [
            Client(
                first_name="Alice",
                last_name="Smith",
                email="alice@example.com",
                height_cm=165.0,
                weight_kg=68.0,
                diet_type="vegetarian",
                meals_per_day=3,
                goal="fat loss",
                medical_condition=None,
            ),
            Client(
                first_name="Bob",
                last_name="Jones",
                email="bob@example.com",
                height_cm=178.0,
                weight_kg=82.0,
                diet_type="no restriction",
                meals_per_day=4,
                goal="muscle gain",
                medical_condition="lactose intolerant",
            ),
            Client(
                first_name="Carol",
                last_name="Lee",
                email="carol@example.com",
                height_cm=170.0,
                weight_kg=72.0,
                diet_type="vegan",
                meals_per_day=3,
                goal="maintenance",
                medical_condition=None,
            ),
        ]
        session.add_all(clients)
        await session.flush()

        # Alice and Bob are assigned to the coach; Carol is unassigned.
        session.add_all([
            CoachAssignment(coach_id=coach.id, client_id=clients[0].id),
            CoachAssignment(coach_id=coach.id, client_id=clients[1].id),
        ])
        await session.commit()

    print("✓ admin@nutrition.app  / admin123")
    print("✓ coach@nutrition.app  / coach123")
    print("✓ 3 clients seeded (Alice + Bob assigned to coach; Carol unassigned)")


if __name__ == "__main__":
    asyncio.run(seed())
