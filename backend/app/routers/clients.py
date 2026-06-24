"""Client endpoints.

GET    /clients                          → scoped list (admin: all; junior: assigned only)
GET    /clients/{id}                     → scoped detail
POST   /clients/import                   → admin only; CSV upload → upsert profiles
POST   /clients/{id}/assign              → admin only; assign client to a junior coach
DELETE /clients/{id}/assign/{coach_id}   → admin only; unassign client from a coach
"""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import client_scope, require_role
from app.database import get_session
from app.models.client import Client, CoachAssignment
from app.models.user import User
from app.schemas.client import AssignRequest, ClientRead
from app.services.csv_import import import_csv

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=List[ClientRead])
async def list_clients(
    scope: Optional[List[UUID]] = Depends(client_scope),
    session: AsyncSession = Depends(get_session),
):
    query = select(Client).order_by(Client.last_name, Client.first_name)
    if scope is not None:
        query = query.where(Client.id.in_(scope))
    result = await session.execute(query)
    return result.scalars().all()


@router.get("/{client_id}", response_model=ClientRead)
async def get_client(
    client_id: UUID,
    scope: Optional[List[UUID]] = Depends(client_scope),
    session: AsyncSession = Depends(get_session),
):
    client = await session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    if scope is not None and client_id not in scope:
        raise HTTPException(status_code=403, detail="Access denied")
    return client


@router.post("/import", status_code=201)
async def import_clients(
    file: UploadFile = File(...),
    _admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    raw = await file.read()
    clients = await import_csv(raw, session)
    return {"imported": len(clients)}


@router.post("/{client_id}/assign", status_code=200)
async def assign_client(
    client_id: UUID,
    body: AssignRequest,
    _admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    client = await session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")

    coach = await session.get(User, body.coach_id)
    if not coach or coach.role != "junior":
        raise HTTPException(status_code=404, detail="Coach not found")

    result = await session.execute(
        select(CoachAssignment).where(
            CoachAssignment.coach_id == body.coach_id,
            CoachAssignment.client_id == client_id,
        )
    )
    if not result.scalar_one_or_none():
        session.add(CoachAssignment(coach_id=body.coach_id, client_id=client_id))
        await session.commit()

    return {"status": "assigned"}


@router.delete("/{client_id}/assign/{coach_id}", status_code=200)
async def unassign_client(
    client_id: UUID,
    coach_id: UUID,
    _admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(CoachAssignment).where(
            CoachAssignment.coach_id == coach_id,
            CoachAssignment.client_id == client_id,
        )
    )
    assignment = result.scalar_one_or_none()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")

    await session.delete(assignment)
    await session.commit()
    return {"status": "unassigned"}
