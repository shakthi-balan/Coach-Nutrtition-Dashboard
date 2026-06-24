"""Password hashing and JWT encode/decode.

All crypto primitives live here so the rest of the app never touches jose or
bcrypt directly — easy to swap algorithms later.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import bcrypt
from jose import jwt

from app.config import settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def create_access_token(subject: Any, extra: Optional[dict] = None) -> str:
    payload = {"sub": str(subject), **(extra or {})}
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload["exp"] = expire
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    """Decode and return the token payload; raises JWTError on any failure."""
    return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
