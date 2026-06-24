"""FastAPI dependencies for auth and access scoping.

Three key dependencies:
  get_current_user — decode JWT, load User row, reject expired/invalid tokens.
  require_role(...)  — factory that 403s if the caller's role isn't in the allowed set.
  client_scope       — returns the set of client IDs the caller may touch
                       (None = admin, no filter; list = junior coach's assignments).
"""

from typing import List, Optional
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.database import get_session
from app.models.client import CoachAssignment
from app.models.user import User

bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id: Optional[str] = payload.get("sub")
        if user_id is None:
            raise exc
    except JWTError:
        raise exc

    user = await session.get(User, UUID(user_id))
    if user is None or not user.is_active:
        raise exc
    return user


def require_role(*roles: str):
    """Dependency factory. Usage: `Depends(require_role("admin"))`."""

    async def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role(s): {list(roles)}",
            )
        return user

    return _check


async def client_scope(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Optional[List[UUID]]:
    """Return the client UUIDs the current user may access.

    None signals "no restriction" (admin). A list contains only the IDs
    the junior coach has been explicitly assigned. Callers check:
        if scope is not None and target_id not in scope: → 403
    """
    if user.role == "admin":
        return None

    result = await session.execute(
        select(CoachAssignment.client_id).where(CoachAssignment.coach_id == user.id)
    )
    return [row[0] for row in result.fetchall()]
