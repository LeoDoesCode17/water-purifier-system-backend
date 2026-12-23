# app/core/auth.py
from datetime import UTC, datetime, timedelta

import jwt
from jwt.exceptions import InvalidTokenError
from sqlmodel import Session

from app.core.config import settings
from app.core.security import hash_password, verify_password, hash_refresh_token
from app.models.user import User
from app.models.auth import TokenPair, RefreshToken
from app.repositories.user import get_by_username

import secrets
from uuid import UUID

# A real hash, computed once. Verifying against it when the username does not
# exist keeps the response time similar to a wrong-password attempt.
DUMMY_HASH = hash_password("dummy-password")


def authenticate_user(session: Session, username: str, password: str) -> User | None:
    user = get_by_username(session, username)
    if not user:
        verify_password(plain_password=password, hashed_password=DUMMY_HASH)
        return None
    if not verify_password(
        plain_password=password, hashed_password=user.hashed_password
    ):
        return None
    return user


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    expires_delta = expires_delta or timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {"sub": subject, "exp": datetime.now(UTC) + expires_delta}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> str | None:
    """Return the username stored in the token, or None if invalid/expired."""
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.jwt_algorithm]
        )
    except InvalidTokenError:
        return None
    return payload.get("sub") or None


def generate_refresh_token() -> tuple[str, str, datetime]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_refresh_token(raw_token=raw_token)
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)
    return raw_token, token_hash, expires_at


def issue_token_pair(session: Session, user_id: UUID) -> TokenPair:
    access_token = create_access_token(str(user_id))
    raw_fresh, token_hash, expires_at = generate_refresh_token()
    session.add(
        RefreshToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
    )
    return TokenPair(
        access_token=access_token, refresh_token=raw_fresh, token_type="bearer"
    )
