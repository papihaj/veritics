import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.security import supabase
from app.schemas import AuthRequest

router = APIRouter()


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/signup")
async def signup(request: AuthRequest):
    """Create a new user account."""
    try:
        response = supabase.auth.sign_up({"email": request.email, "password": request.password})
        return {"message": "User created", "user_id": response.user.id}
    except Exception as e:
        logging.error(f"Signup error for {request.email}: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Signup failed: {str(e)}")


@router.post("/login")
async def login(request: AuthRequest):
    """Login and get access token with refresh token."""
    try:
        response = supabase.auth.sign_in_with_password(
            {"email": request.email, "password": request.password}
        )
        return {
            "access_token": response.session.access_token,
            "refresh_token": response.session.refresh_token,
            "token_type": "bearer",
            "expires_in": response.session.expires_in,
        }
    except Exception as e:
        # Log the actual error for debugging
        logging.error(f"Login error for {request.email}: {str(e)}")
        raise HTTPException(status_code=401, detail=f"Invalid credentials: {str(e)}")


@router.post("/refresh")
async def refresh_token(request: RefreshRequest):
    """Refresh an expired access token using a refresh token."""
    try:
        response = supabase.auth.refresh_session(request.refresh_token)
        if not response.session:
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        return {
            "access_token": response.session.access_token,
            "refresh_token": response.session.refresh_token,
            "token_type": "bearer",
            "expires_in": response.session.expires_in,
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Failed to refresh token")
