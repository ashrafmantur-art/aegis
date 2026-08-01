from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    hash_password,
    verify_password,
    verify_password_reset_token,
)
from app.models.user import User
from app.schemas.user import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    ResetPasswordRequest,
    Token,
    UserCreate,
    UserOut,
)
from app.services.email_service import send_password_reset_email

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.RATE_LIMIT_AUTH)
def register(
    request: Request,
    response: Response,  # required by slowapi to attach X-RateLimit-* headers; see app/core/rate_limit.py
    user_in: UserCreate,
    db: Annotated[Session, Depends(get_db)],
):
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if db.query(User).filter(User.username == user_in.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")

    user = User(
        email=user_in.email,
        username=user_in.username,
        hashed_password=hash_password(user_in.password),
        full_name=user_in.full_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
@limiter.limit(settings.RATE_LIMIT_AUTH)
def login(
    request: Request,
    response: Response,  # required by slowapi to attach X-RateLimit-* headers; see app/core/rate_limit.py
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
):
    # OAuth2PasswordRequestForm always names the field "username" —
    # here we treat whatever is submitted in it as the user's email.
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    token = create_access_token(subject=str(user.id), extra_claims={"role": user.role})
    return Token(access_token=token)


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: Annotated[User, Depends(get_current_user)]):
    return current_user


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
@limiter.limit(settings.RATE_LIMIT_AUTH)
def forgot_password(
    request: Request,
    response: Response,  # required by slowapi to attach X-RateLimit-* headers; see app/core/rate_limit.py
    body: ForgotPasswordRequest,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Always returns the same generic message regardless of whether the email
    is registered -- this prevents user enumeration (an attacker probing
    which emails have accounts). The reset link is always sent through
    app/services/email_service.py (real SMTP delivery if configured,
    otherwise logged to the console); additionally, outside production,
    the raw token is also returned directly in the response so the
    frontend can drive a real, working reset flow without needing SMTP
    configured for local dev.
    """
    generic_message = "If that email is registered, a password reset link has been generated."
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        return ForgotPasswordResponse(detail=generic_message)

    token = create_password_reset_token(str(user.id), user.hashed_password)
    reset_url = f"{settings.FRONTEND_URL}/forgot-password?token={token}"
    send_password_reset_email(user.email, reset_url)

    reset_token = None if settings.ENVIRONMENT == "production" else token
    return ForgotPasswordResponse(detail=generic_message, reset_token=reset_token)


@router.post("/reset-password", response_model=UserOut)
def reset_password(body: ResetPasswordRequest, db: Annotated[Session, Depends(get_db)]):
    # We don't know which user a token belongs to until we decode it, and
    # verifying it requires that user's *current* password hash (it's part
    # of the signature check) -- so we first read the unverified subject
    # claim just to look up the candidate user, then verify properly
    # against that user's real hash before trusting anything in the token.
    import uuid as _uuid

    from jose import jwt as _jwt

    try:
        unverified_payload = _jwt.get_unverified_claims(body.token)
        candidate_id = _uuid.UUID(unverified_payload.get("sub", ""))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    user = db.query(User).filter(User.id == candidate_id).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    verified_user_id = verify_password_reset_token(body.token, user.hashed_password)
    if verified_user_id != str(user.id):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    user.hashed_password = hash_password(body.new_password)
    db.commit()
    db.refresh(user)
    return user


@router.post("/change-password", response_model=UserOut)
def change_password(
    body: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    """Authenticated password change from the Settings page -- distinct from
    /reset-password, which is for a user who's locked out and has no valid
    session at all."""
    if not verify_password(body.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    current_user.hashed_password = hash_password(body.new_password)
    db.commit()
    db.refresh(current_user)
    return current_user
