"""M3 plan generation acceptance tests.

The Anthropic API is mocked — tests are fast and deterministic.
"""

import json
from contextlib import contextmanager
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.client import Client, CoachAssignment
from app.models.user import User

_MOCK_MODEL = "claude-haiku-4-5-20251001"

# The model now returns structured JSON (see app.services.llm) — a distinctive
# food name/macro combo here lets tests prove it survives all the way to the
# Excel export untouched.
_MOCK_FOOD = "1 Whole egg + 2 egg White / Half scoop plant protein"
_MOCK_PLAN_JSON = {
    "meals": [
        {
            "label": "Breakfast (Post workout)",
            "items": [
                {"food": _MOCK_FOOD, "protein_g": 13, "carb_g": 0, "fat_g": 5, "calories": 110},
            ],
            "note": "Example: Spinach, Broccoli, Cucumber, Green beans etc",
        },
        {"label": "Lunch", "items": [
            {"food": "100g Chicken / Low fat paneer", "protein_g": 20, "carb_g": 4.5, "fat_g": 10, "calories": 190},
        ]},
        {"label": "Evening Snack", "items": [
            {"food": "100g Apple / Papaya", "protein_g": 0.3, "carb_g": 14, "fat_g": 0.3, "calories": 60},
        ]},
        {"label": "Dinner", "items": [
            {"food": "100g Chicken / Low fat paneer", "protein_g": 20, "carb_g": 4.5, "fat_g": 10, "calories": 190},
        ]},
    ],
    "supplements": [
        {"name": "Vit D3 60k IU (Post lunch)", "frequency": "One capsule weekly"},
    ],
    "health_advisory": None,
}
_MOCK_PLAN = json.dumps(_MOCK_PLAN_JSON)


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
    assert _MOCK_FOOD in data["plan_text"]
    assert data["plan_data"]["meals"][0]["items"][0]["food"] == _MOCK_FOOD
    assert data["plan_data"]["totals"]["calories"] == 550  # 110+190+60+190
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

    # The core fix under test: every generated food item, its macros, and the
    # supplement suggestion must survive into the spreadsheet unchanged.
    wb = load_workbook(BytesIO(resp.content))
    ws = wb.active
    cell_values = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
    assert _MOCK_FOOD in cell_values
    assert 13 in cell_values  # protein_g for the breakfast item
    assert "Vit D3 60k IU (Post lunch)" in cell_values
    assert "550cal" in cell_values  # Approximate Values totals row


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
