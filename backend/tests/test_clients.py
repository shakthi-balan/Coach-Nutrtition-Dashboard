"""M2 client and scope acceptance tests."""

import io
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.client import Client, CoachAssignment
from app.models.user import User


async def _login(client: AsyncClient, email: str, password: str = "testpass") -> str:
    resp = await client.post("/auth/login", json={"email": email, "password": password})
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_admin_sees_all_clients(
    client: AsyncClient, admin_user: User, sample_client: Client
):
    token = await _login(client, "admin@test.com")
    resp = await client.get("/clients", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    ids = [c["id"] for c in resp.json()]
    assert str(sample_client.id) in ids


@pytest.mark.asyncio
async def test_coach_sees_only_assigned(
    client: AsyncClient,
    coach_user: User,
    sample_client: Client,
    db_session: AsyncSession,
):
    # Assign sample_client to coach.
    db_session.add(CoachAssignment(coach_id=coach_user.id, client_id=sample_client.id))
    await db_session.commit()

    # Add a second client that is NOT assigned.
    other = Client(first_name="Other", last_name="Person", email="other@x.com", weight_kg=70, goal="maintenance")
    db_session.add(other)
    await db_session.commit()

    token = await _login(client, "coach@test.com")
    resp = await client.get("/clients", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    ids = [c["id"] for c in resp.json()]
    assert str(sample_client.id) in ids
    assert str(other.id) not in ids


@pytest.mark.asyncio
async def test_coach_denied_unassigned_detail(
    client: AsyncClient,
    coach_user: User,
    sample_client: Client,
):
    # Coach has no assignment — should 403.
    token = await _login(client, "coach@test.com")
    resp = await client.get(
        f"/clients/{sample_client.id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_csv_import(client: AsyncClient, admin_user: User):
    token = await _login(client, "admin@test.com")
    csv_content = (
        "first_name,last_name,email,weight_kg,goal\n"
        "Jane,Doe,jane@example.com,62,fat loss\n"
        "John,Doe,john@example.com,80,muscle gain\n"
    )
    resp = await client.post(
        "/clients/import",
        files={"file": ("clients.csv", io.BytesIO(csv_content.encode()), "text/csv")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    assert resp.json()["imported"] == 2


@pytest.mark.asyncio
async def test_assign_client(
    client: AsyncClient,
    admin_user: User,
    coach_user: User,
    sample_client: Client,
):
    token = await _login(client, "admin@test.com")
    resp = await client.post(
        f"/clients/{sample_client.id}/assign",
        json={"coach_id": str(coach_user.id)},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "assigned"
