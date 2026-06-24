"""M3 plan generation acceptance tests.

The Anthropic API is mocked — tests are fast and deterministic.
"""

from contextlib import contextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.client import Client, CoachAssignment
from app.models.user import User

_MOCK_PLAN = "**Day 1**\n- Meal 1 (Breakfast): Oatmeal with berries, 300g\n"
_MOCK_MODEL = "claude-haiku-4-5-20251001"


@contextmanager
def _mock_anthropic():
    """Patch both the Anthropic client and the API key check."""
    mock_cls = MagicMock()
    mock_instance = MagicMock()
    mock_cls.return_value = mock_instance
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=_MOCK_PLAN)]
    mock_message.model = _MOCK_MODEL
    mock_instance.messages.create = AsyncMock(return_value=mock_message)

    with patch("app.services.llm.anthropic.AsyncAnthropic", mock_cls), \
         patch("app.services.llm.settings.ANTHROPIC_API_KEY", "test-key"):
        yield


async def _login(client: AsyncClient, email: str) -> str:
    resp = await client.post("/auth/login", json={"email": email, "password": "testpass"})
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_generate_plan_as_admin(
    client: AsyncClient, admin_user: User, sample_client: Client
):
    token = await _login(client, "admin@test.com")
    with _mock_anthropic():
        resp = await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={"week_no": 1},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["plan_text"] == _MOCK_PLAN
    assert data["protein_g"] > 0
    assert data["model_used"] == _MOCK_MODEL
    assert data["client_id"] == str(sample_client.id)


@pytest.mark.asyncio
async def test_generate_plan_with_cal_override(
    client: AsyncClient, admin_user: User, sample_client: Client
):
    token = await _login(client, "admin@test.com")
    with _mock_anthropic():
        resp = await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={"cal_override": 1800, "week_no": 1},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 201
    assert resp.json()["cal_target"] == 1800.0


@pytest.mark.asyncio
async def test_generate_plan_with_macro_overrides(
    client: AsyncClient, admin_user: User, sample_client: Client
):
    token = await _login(client, "admin@test.com")
    with _mock_anthropic():
        resp = await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={
                "week_no": 1,
                "cal_override": 2200,
                "protein_override": 180,
                "carb_override": 220,
                "fat_override": 65,
            },
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["cal_target"] == 2200.0
    assert data["protein_g"] == 180.0
    assert data["carb_g"] == 220.0
    assert data["fat_g"] == 65.0


@pytest.mark.asyncio
async def test_export_plan_excel(
    client: AsyncClient, admin_user: User, sample_client: Client
):
    token = await _login(client, "admin@test.com")
    with _mock_anthropic():
        gen = await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={"week_no": 1},
            headers={"Authorization": f"Bearer {token}"},
        )
    plan_id = gen.json()["id"]

    resp = await client.get(
        f"/plans/{plan_id}/export-excel",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert resp.content[:2] == b"PK"  # xlsx is a zip archive
    assert len(resp.content) > 0


@pytest.mark.asyncio
async def test_export_plan_excel_denied_for_unassigned_coach(
    client: AsyncClient,
    admin_user: User,
    coach_user: User,
    sample_client: Client,
):
    admin_token = await _login(client, "admin@test.com")
    with _mock_anthropic():
        gen = await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={"week_no": 1},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
    plan_id = gen.json()["id"]

    coach_token = await _login(client, "coach@test.com")
    resp = await client.get(
        f"/plans/{plan_id}/export-excel",
        headers={"Authorization": f"Bearer {coach_token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_plan_history_grows(
    client: AsyncClient, admin_user: User, sample_client: Client
):
    token = await _login(client, "admin@test.com")
    with _mock_anthropic():
        await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={"week_no": 1},
            headers={"Authorization": f"Bearer {token}"},
        )
        await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={"week_no": 1},
            headers={"Authorization": f"Bearer {token}"},
        )

    resp = await client.get(
        f"/clients/{sample_client.id}/plans",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert len(resp.json()) == 2


@pytest.mark.asyncio
async def test_coach_cannot_generate_for_unassigned(
    client: AsyncClient,
    coach_user: User,
    sample_client: Client,
):
    token = await _login(client, "coach@test.com")
    with _mock_anthropic():
        resp = await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={"week_no": 1},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_coach_can_generate_for_assigned(
    client: AsyncClient,
    coach_user: User,
    sample_client: Client,
    db_session: AsyncSession,
):
    db_session.add(CoachAssignment(coach_id=coach_user.id, client_id=sample_client.id))
    await db_session.commit()

    token = await _login(client, "coach@test.com")
    with _mock_anthropic():
        resp = await client.post(
            f"/clients/{sample_client.id}/generate-plan",
            json={"week_no": 1},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 201
