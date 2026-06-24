"""Staff user request schemas (admin CRUD on admin/coach accounts)."""

from typing import Optional

from pydantic import BaseModel, field_validator

ALLOWED_ROLES = {"admin", "junior"}


def _check_role(v: Optional[str]) -> Optional[str]:
    if v is not None and v not in ALLOWED_ROLES:
        raise ValueError(f"role must be one of {sorted(ALLOWED_ROLES)}")
    return v


class UserCreate(BaseModel):
    email: str
    password: str
    name: str
    role: str

    _validate_role = field_validator("role")(_check_role)


class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None

    _validate_role = field_validator("role")(_check_role)
