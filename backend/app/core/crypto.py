"""AES-256-GCM credential vault for OAuth2 tokens, service accounts, and API keys."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_ENVELOPE_PREFIX = "v1"
_NONCE_BYTES = 12
_HKDF_INFO = b"echo-seo-credential-vault-v1"


class CryptoVaultError(ValueError):
    """Raised when encryption or decryption of vaulted credentials fails."""


def _derive_aes256_key(master_key: str) -> bytes:
    """Derive a deterministic 256-bit AES key from an arbitrary or base64 master key."""
    if not master_key or not master_key.strip():
        raise CryptoVaultError("Master key must not be empty")
    raw_bytes = master_key.strip().encode("utf-8")
    hkdf = HKDF(
        algorithm=SHA256(),
        length=32,
        salt=hashlib.sha256(b"echo-seo-vault-salt").digest(),
        info=_HKDF_INFO,
    )
    return hkdf.derive(raw_bytes)


def encrypt_json(payload: dict[str, Any], master_key: str, *, aad: str = "google_vault") -> str:
    """Encrypt a JSON-serializable dict with AES-256-GCM into a versioned string."""
    key = _derive_aes256_key(master_key)
    nonce = os.urandom(_NONCE_BYTES)
    plaintext = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad.encode("utf-8"))
    nonce_b64 = base64.urlsafe_b64encode(nonce).decode("ascii")
    ct_b64 = base64.urlsafe_b64encode(ciphertext).decode("ascii")
    return f"{_ENVELOPE_PREFIX}:{nonce_b64}:{ct_b64}"


def decrypt_json(token: str, master_key: str, *, aad: str = "google_vault") -> dict[str, Any]:
    """Decrypt a versioned AES-256-GCM token back into a dictionary."""
    try:
        version, nonce_b64, ct_b64 = token.split(":", 2)
    except ValueError as exc:
        raise CryptoVaultError("Malformed encrypted credential envelope") from exc
    if version != _ENVELOPE_PREFIX:
        raise CryptoVaultError(f"Unsupported credential envelope version: {version}")

    try:
        nonce = base64.urlsafe_b64decode(nonce_b64.encode("ascii"))
        ciphertext = base64.urlsafe_b64decode(ct_b64.encode("ascii"))
        key = _derive_aes256_key(master_key)
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad.encode("utf-8"))
        loaded = json.loads(plaintext.decode("utf-8"))
    except (InvalidTag, ValueError, TypeError) as exc:
        raise CryptoVaultError("Failed to decrypt credential envelope") from exc

    if not isinstance(loaded, dict):
        raise CryptoVaultError("Decrypted payload is not a JSON object")
    return loaded
