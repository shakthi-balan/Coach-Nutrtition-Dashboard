"""Tests for the /health endpoint (M0 acceptance).

Verifies the app responds 200 and reports the database as reachable — i.e. the
full app+DB slice is wired together.
"""

import pytest


@pytest.mark.asyncio
async def test_health_ok(client):
    resp = await client.get("/health")

    # The endpoint must always answer 200 if the app is up.
    assert resp.status_code == 200

    body = resp.json()
    assert body["status"] == "ok"
    # A green DB check confirms the session + engine are correctly configured.
    assert body["db"] == "ok"
    # App name flows through from settings.
    assert "app" in body
