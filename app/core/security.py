from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import SECRET_KEY

security = HTTPBearer()
_ALGORITHM = "HS256"
_TOKEN_EXPIRE_HOURS = 24 * 7  # 7 days


class _User:
    """Minimal user object returned by get_current_user."""

    def __init__(self, user_id: int, email: str):
        self.id = str(user_id)
        self.email = email


def create_access_token(user_id: int, email: str) -> str:
    payload = {
        "sub": str(user_id),
        "email": email,
        "exp": datetime.now(tz=timezone.utc) + timedelta(hours=_TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=_ALGORITHM)


async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[_ALGORITHM])
        user_id = int(payload["sub"])
        email = payload.get("email", "")
        return _User(user_id, email)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
