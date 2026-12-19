"""Unit tests for Argon2id password hashing and JWT token lifecycle."""

from __future__ import annotations

import uuid

import pytest

from app.core.security import (
    AuthenticationError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification() -> None:
    """Passwords hash with Argon2id and verify strictly."""
    hashed = hash_password("Sup3rS3cret!Pass")
    assert hashed.startswith("$argon2")
    assert verify_password("Sup3rS3cret!Pass", hashed) is True
    assert verify_password("wrong-password", hashed) is False
    assert verify_password("any", "corrupted-hash") is False


def test_short_password_rejected() -> None:
    """Passwords shorter than 8 characters must be rejected."""
    with pytest.raises(ValueError):
        hash_password("short")


def test_jwt_create_and_decode_roundtrip() -> None:
    """JWT access token preserves user_id, email, and role."""
    uid = uuid.uuid4()
    token = create_access_token(uid, "jayesh@example.com", "owner")
    claims = decode_access_token(token)
    assert claims.user_id == uid
    assert claims.email == "jayesh@example.com"
    assert claims.role == "owner"


def test_jwt_expired_or_tampered_rejected() -> None:
    """Expired or tampered JWT tokens must raise AuthenticationError."""
    uid = uuid.uuid4()
    expired = create_access_token(uid, "jayesh@example.com", "owner", expires_minutes=-1)
    with pytest.raises(AuthenticationError):
        decode_access_token(expired)

    with pytest.raises(AuthenticationError):
        decode_access_token("not.a.valid.jwt")
