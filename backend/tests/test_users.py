"""Admin CRUD acceptance tests for staff accounts and client assignment."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.client import Client, CoachAssignment
from app.models.user import User


async def _login(client: AsyncClient, email: str, password: str = "testpass") -> str:
    resp = await client.post("/auth/login", json={"email": email, "password": password})
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_admin_creates_coach(client: AsyncClient, admin_user: User):
    token = await _login(client, "admin@test.com")
    resp = await client.post(
        "/users",
        json={"email": "newcoach@test.com", "password": "pw12345", "name": "New Coach", "role": "junior"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "newcoach@test.com"
    assert data["role"] == "junior"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_create_user_duplicate_email_rejected(client: AsyncClient, admin_user: User):
    token = await _login(client, "admin@test.com")
    resp = await client.post(
        "/users",
        json={"email": "admin@test.com", "password": "pw12345", "name": "Dup", "role": "admin"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_create_user_invalid_role_rejected(client: AsyncClient, admin_user: User):
    token = await _login(client, "admin@test.com")
    resp = await client.post(
        "/users",
        json={"email": "x@test.com", "password": "pw12345", "name": "X", "role": "superadmin"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_junior_cannot_manage_users(client: AsyncClient, coach_user: User):
    token = await _login(client, "coach@test.com")
    resp = await client.get("/users", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_lists_users(client: AsyncClient, admin_user: User, coach_user: User):
    token = await _login(client, "admin@test.com")
    resp = await client.get("/users", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    emails = [u["email"] for u in resp.json()]
    assert "admin@test.com" in emails
    assert "coach@test.com" in emails


@pytest.mark.asyncio
async def test_admin_updates_user_role_and_name(client: AsyncClient, admin_user: User, coach_user: User):
    token = await _login(client, "admin@test.com")
    resp = await client.patch(
        f"/users/{coach_user.id}",
        json={"name": "Renamed Coach", "role": "admin"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Renamed Coach"
    assert data["role"] == "admin"


@pytest.mark.asyncio
async def test_deactivate_user(client: AsyncClient, admin_user: User, coach_user: User):
    token = await _login(client, "admin@test.com")
    resp = await client.delete(f"/users/{coach_user.id}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False

    # Deactivated user can no longer log in.
    login_resp = await client.post("/auth/login", json={"email": "coach@test.com", "password": "testpass"})
    assert login_resp.status_code == 401


@pytest.mark.asyncio
async def test_admin_cannot_deactivate_self(client: AsyncClient, admin_user: User):
    token = await _login(client, "admin@test.com")
    resp = await client.delete(f"/users/{admin_user.id}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_list_assigned_clients_for_coach(
    client: AsyncClient,
    admin_user: User,
    coach_user: User,
    sample_client: Client,
    db_session: AsyncSession,
):
    db_session.add(CoachAssignment(coach_id=coach_user.id, client_id=sample_client.id))
    await db_session.commit()

    token = await _login(client, "admin@test.com")
    resp = await client.get(
        f"/users/{coach_user.id}/clients", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    ids = [c["id"] for c in resp.json()]
    assert str(sample_client.id) in ids


@pytest.mark.asyncio
async def test_unassign_client(
    client: AsyncClient,
    admin_user: User,
    coach_user: User,
    sample_client: Client,
    db_session: AsyncSession,
):
    db_session.add(CoachAssignment(coach_id=coach_user.id, client_id=sample_client.id))
    await db_session.commit()

    token = await _login(client, "admin@test.com")
    resp = await client.delete(
        f"/clients/{sample_client.id}/assign/{coach_user.id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "unassigned"

    follow_up = await client.get(
        f"/users/{coach_user.id}/clients", headers={"Authorization": f"Bearer {token}"}
    )
    assert follow_up.json() == []
