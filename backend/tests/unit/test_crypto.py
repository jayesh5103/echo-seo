"""Unit tests for AES-256-GCM crypto vault and secret redaction."""

from __future__ import annotations

import pytest

from app.core.crypto import CryptoVaultError, decrypt_json, encrypt_json
from app.core.redaction import redact_secrets


def test_encrypt_decrypt_roundtrip() -> None:
    """Encrypted payload should round-trip identically with correct master key."""
    payload = {"access_token": "ya29.secret", "refresh_token": "1//refresh", "tier": 2}
    key = "test-master-secret-key-01"
    token = encrypt_json(payload, key)

    assert token.startswith("v1:")
    assert "ya29.secret" not in token
    assert decrypt_json(token, key) == payload


def test_encrypt_uses_unique_nonce_each_call() -> None:
    """Encrypting the same payload twice must yield different ciphertexts."""
    payload = {"api_key": "AIzaSyExampleKey123456"}
    key = "test-master-secret-key-01"
    assert encrypt_json(payload, key) != encrypt_json(payload, key)


def test_decrypt_rejects_wrong_key_tampering_and_bad_aad() -> None:
    """Tampered ciphertexts, wrong keys, or mismatched AAD must fail loudly."""
    token = encrypt_json({"secret": "value"}, "correct-key", aad="vault-a")

    with pytest.raises(CryptoVaultError):
        decrypt_json(token, "wrong-key", aad="vault-a")

    with pytest.raises(CryptoVaultError):
        decrypt_json(token, "correct-key", aad="vault-b")

    with pytest.raises(CryptoVaultError):
        decrypt_json("v2:abc:def", "correct-key")

    with pytest.raises(CryptoVaultError):
        decrypt_json("not-valid", "correct-key")


def test_encrypt_rejects_empty_key() -> None:
    """Empty master key must raise CryptoVaultError."""
    with pytest.raises(CryptoVaultError):
        encrypt_json({"a": 1}, "   ")


def test_redact_secrets_scrubs_google_and_oauth_tokens() -> None:
    """Secret redactor removes API keys, OAuth literals, bearer tokens, and JSON secrets."""
    raw = (
        "Failed GET https://www.googleapis.com/psi?key=AIzaSyAbcdef1234567890&url=x "
        'headers={"Authorization": "Bearer ya29.abc_123"} '
        'body={"refresh_token": "1//0gXYZ123", "client_secret": "GOCSPX-secret99"}'
    )
    scrubbed = redact_secrets(raw)
    assert "AIzaSyAbcdef1234567890" not in scrubbed
    assert "ya29.abc_123" not in scrubbed
    assert "1//0gXYZ123" not in scrubbed
    assert "GOCSPX-secret99" not in scrubbed
    assert "<REDACTED" in scrubbed
