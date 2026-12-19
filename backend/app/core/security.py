"""Password hashing (Argon2id) and JWT token helpers."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings

_hasher = PasswordHasher()


class AuthenticationError(ValueError):
    """Raised when JWT decoding or validation fails."""


@dataclass(frozen=True)
class TokenClaims:
    """Decoded JWT claims."""

    user_id: uuid.UUID
    email: str
    role: str


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return bool(_hasher.verify(password_hash, password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(
    user_id: uuid.UUID,
    email: str,
    role: str,
    *,
    expires_minutes: int | None = None,
) -> str:
    """Issue a signed JWT access token."""
    settings = get_settings()
    ttl = expires_minutes if expires_minutes is not None else settings.echo_jwt_expire_minutes
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, settings.echo_jwt_secret, algorithm=settings.echo_jwt_algorithm)


def decode_access_token(token: str) -> TokenClaims:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.echo_jwt_secret,
            algorithms=[settings.echo_jwt_algorithm],
        )
        return TokenClaims(
            user_id=uuid.UUID(str(payload["sub"])),
            email=str(payload["email"]),
            role=str(payload["role"]),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AuthenticationError("Invalid or expired access token") from exc
