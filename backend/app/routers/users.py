"""Admin CRUD over staff (admin + junior coach) accounts.

GET    /users              → list all staff
POST   /users              → create a new admin or coach
GET    /users/{id}         → single user detail
PATCH  /users/{id}         → update name/role/is_active/password
DELETE /users/{id}         → deactivate (soft delete)
GET    /users/{id}/clients → clients currently assigned to this coach

All endpoints require the admin role. Assigning/unassigning clients to a
coach happens via the existing /clients/{id}/assign(/...) endpoints in
clients.py, which already own that relationship.
"""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_role
from app.core.security import hash_password
from app.database import get_session
from app.models.client import Client, CoachAssignment
from app.models.user import User
from app.schemas.auth import UserRead
from app.schemas.client import ClientRead
from app.schemas.user import UserCreate, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=List[UserRead])
async def list_users(
    _admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(select(User).order_by(User.name))
    return result.scalars().all()


@router.post("", response_model=UserRead, status_code=201)
async def create_user(
    body: UserCreate,
    _admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    existing = await session.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already in use")

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        name=body.name,
        role=body.role,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@router.get("/{user_id}", response_model=UserRead)
async def get_user(
    user_id: UUID,
    _admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: UUID,
    body: UserUpdate,
    admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user_id == admin.id and body.is_active is False:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account")

    if body.name is not None:
        user.name = body.name
    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.password is not None:
        user.hashed_password = hash_password(body.password)

    await session.commit()
    await session.refresh(user)
    return user


@router.delete("/{user_id}", response_model=UserRead)
async def deactivate_user(
    user_id: UUID,
    admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    """Soft-deletes by setting is_active=False.

    Hard deletion isn't offered: nutrition_plans.created_by and
    coach_assignments.coach_id both reference this row, so removing it would
    orphan plan history. Deactivating preserves the audit trail while
    blocking login (get_current_user rejects inactive users).
    """
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account")

    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    await session.commit()
    await session.refresh(user)
    return user


@router.get("/{user_id}/clients", response_model=List[ClientRead])
async def list_assigned_clients(
    user_id: UUID,
    _admin: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    coach = await session.get(User, user_id)
    if not coach:
        raise HTTPException(status_code=404, detail="User not found")

    result = await session.execute(
        select(Client)
        .join(CoachAssignment, CoachAssignment.client_id == Client.id)
        .where(CoachAssignment.coach_id == user_id)
        .order_by(Client.last_name, Client.first_name)
    )
    return result.scalars().all()
