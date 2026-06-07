import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import create_access_token
from app.db.schema import User
from app.schemas import AuthRequest

router = APIRouter()
_TOKEN_EXPIRE_SECONDS = 7 * 24 * 3600
_DEMO_EMAIL = "demo@veritics.app"


def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def _verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


class RefreshRequest(BaseModel):
    refresh_token: str


@router.get("/demo-login")
async def demo_login(db: Session = Depends(get_db)):
    """Return a JWT for the shared demo account. Creates it on first call."""
    user = db.query(User).filter(User.email == _DEMO_EMAIL).first()
    if not user:
        user = User(email=_DEMO_EMAIL, hashed_password="demo-no-password-login-only")
        db.add(user)
        db.commit()
        db.refresh(user)
    token = create_access_token(user.id, user.email)
    return {"access_token": token, "token_type": "bearer", "expires_in": _TOKEN_EXPIRE_SECONDS}


@router.post("/signup")
async def signup(request: AuthRequest, db: Session = Depends(get_db)):
    """Create a new local user account."""
    if db.query(User).filter(User.email == request.email).first():
        raise HTTPException(status_code=400, detail="Signup failed: Email already registered")
    user = User(email=request.email, hashed_password=_hash_password(request.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"message": "User created", "user_id": str(user.id)}


@router.post("/login")
async def login(request: AuthRequest, db: Session = Depends(get_db)):
    """Login and receive a JWT access token."""
    user = db.query(User).filter(User.email == request.email).first()
    if not user or not _verify_password(request.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(user.id, user.email)
    return {
        "access_token": token,
        "refresh_token": token,
        "token_type": "bearer",
        "expires_in": _TOKEN_EXPIRE_SECONDS,
    }


@router.post("/refresh")
async def refresh_token(request: RefreshRequest, db: Session = Depends(get_db)):
    """Issue a fresh token given a still-valid (or recently-expired) refresh token."""
    import jwt as pyjwt

    from app.core.config import SECRET_KEY
    from app.core.security import _ALGORITHM

    try:
        payload = pyjwt.decode(
            request.refresh_token,
            SECRET_KEY,
            algorithms=[_ALGORITHM],
            options={"verify_exp": False},
        )
        user_id = int(payload["sub"])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    token = create_access_token(user.id, user.email)
    return {
        "access_token": token,
        "refresh_token": token,
        "token_type": "bearer",
        "expires_in": _TOKEN_EXPIRE_SECONDS,
    }
