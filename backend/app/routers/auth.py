"""
app/routers/auth.py
===================
Platform JWT authentication.
"""

from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from jose import jwt
from app.config import settings

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int


def create_access_token(sub: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=settings.JWT_EXPIRE_HOURS)
    return jwt.encode(
        {"sub": sub, "exp": expire},
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest):
    if body.username != settings.ADMIN_USERNAME or body.password != settings.ADMIN_PASSWORD:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(body.username)
    return TokenResponse(
        access_token=token,
        expires_in=settings.JWT_EXPIRE_HOURS * 3600,
    )


@router.get("/environments")
async def list_environments():
    """Return all configured environments."""
    from app.config import ENVIRONMENTS
    return {
        name: cfg.to_dict()
        for name, cfg in ENVIRONMENTS.items()
    }


@router.post("/token/{environment}")
async def get_api_token(environment: str):
    """Manually trigger OAuth token generation for an environment."""
    from app.core.token_manager import get_token
    try:
        token = await get_token(environment, force_refresh=True)
        return {"environment": environment, "status": "ok", "token_preview": token[:40] + "..."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
