"""
User authentication, registration, session info, and reauthentication endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    hash_password,
    is_demo_user_blocked_in_production,
    verify_password,
)
from app.models.models import ApplicationSetting, User

router = APIRouter(prefix="/api/users", tags=["User Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ReauthRequest(BaseModel):
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    is_active: bool

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


@router.post("/register", response_model=AuthTokenResponse)
def register_user(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user account and return a JWT session token."""
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email is already registered.")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(ApplicationSetting(user_id=user.id))
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=user)


@router.post("/login", response_model=AuthTokenResponse)
def login_user(payload: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate user credentials and return a JWT session token."""
    if is_demo_user_blocked_in_production(payload.email):
        raise HTTPException(
            status_code=403,
            detail="Demo workspace login is disabled in production.",
        )
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is disabled.")

    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=user)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user's profile."""
    return current_user


@router.post("/reauth")
def reauthenticate_user(
    payload: ReauthRequest,
    current_user: User = Depends(get_current_user),
):
    """Verify user password before sensitive account operations."""
    if not verify_password(payload.password, current_user.password_hash):
        raise HTTPException(status_code=403, detail="Reauthentication failed: invalid password.")
    return {"verified": True}
