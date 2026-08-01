from datetime import datetime, timedelta, timezone
from typing import Any
import hashlib

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str, extra_claims: dict[str, Any] | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode: dict[str, Any] = {"sub": subject, "exp": expire}
    if extra_claims:
        to_encode.update(extra_claims)
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


def _password_fingerprint(current_hashed_password: str) -> str:
    """Short, non-reversible fingerprint of the current password hash, embedded in
    reset tokens so a token becomes invalid the instant the password is changed
    (whether via that same reset or any other route) without needing a
    separate revocation table."""
    return hashlib.sha256(current_hashed_password.encode()).hexdigest()[:16]


def create_password_reset_token(user_id: str, current_hashed_password: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=30)
    to_encode = {
        "sub": user_id,
        "type": "password_reset",
        "pwfp": _password_fingerprint(current_hashed_password),
        "exp": expire,
    }
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def verify_password_reset_token(token: str, current_hashed_password: str) -> str | None:
    """Returns the user id the token was issued for, or None if the token is
    invalid, expired, not a password_reset token, or the password has
    already changed since it was issued."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None
    if payload.get("type") != "password_reset":
        return None
    if payload.get("pwfp") != _password_fingerprint(current_hashed_password):
        return None
    return payload.get("sub")
