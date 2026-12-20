"""Google OAuth2 PKCE, Service Account JWT, and encrypted credential vault."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx
import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import CryptoVaultError, decrypt_json, encrypt_json
from app.core.redaction import redact_secrets
from app.models.entities import GoogleConnection

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

ALLOWED_GOOGLE_HOSTS = frozenset(
    {
        "accounts.google.com",
        "oauth2.googleapis.com",
        "www.googleapis.com",
        "searchconsole.googleapis.com",
        "analyticsadmin.googleapis.com",
        "analyticsdata.googleapis.com",
        "pagespeedonline.googleapis.com",
        "chromeuxreport.googleapis.com",
    }
)

GSC_READONLY_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
GA4_READONLY_SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
USERINFO_EMAIL_SCOPE = "https://www.googleapis.com/auth/userinfo.email"
ADS_SCOPE = "https://www.googleapis.com/auth/adwords"

DEFAULT_OAUTH_SCOPES: tuple[str, ...] = (
    GSC_READONLY_SCOPE,
    GA4_READONLY_SCOPE,
    USERINFO_EMAIL_SCOPE,
)


class GoogleAuthError(ValueError):
    """Raised when Google OAuth, Service Account, or token refresh fails."""

    def __init__(self, message: str, *, revoked: bool = False) -> None:
        super().__init__(redact_secrets(message))
        self.revoked = revoked


def ensure_google_https_url(url: str) -> None:
    """Enforce strict HTTPS + Google host allowlist before outbound credential calls."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in ALLOWED_GOOGLE_HOSTS:
        raise GoogleAuthError(f"Refused non-allowlisted Google endpoint host: {host}")


def detect_credential_tier(
    auth_mode: str,
    scopes_granted: list[str] | None = None,
) -> int:
    """Compute EchoSEO Credential Tier (0=API Key, 1=+GSC, 2=+GA4, 3=+Ads)."""
    if auth_mode == "api_key_only":
        return 0
    scopes = set(scopes_granted or [])
    if ADS_SCOPE in scopes:
        return 3
    if GA4_READONLY_SCOPE in scopes:
        return 2
    if GSC_READONLY_SCOPE in scopes:
        return 1
    if auth_mode == "service_account":
        # Service accounts request both GSC + GA4 readonly scopes by default
        return 2
    return 0


def generate_pkce_pair() -> tuple[str, str]:
    """Generate RFC 7636 PKCE (code_verifier, S256 code_challenge)."""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def build_oauth_authorization_url(
    *,
    user_id: uuid.UUID,
    scopes: list[str] | None = None,
    property_id: uuid.UUID | None = None,
) -> tuple[str, str]:
    """Build Google OAuth2 PKCE consent URL and encrypted CSRF state token."""
    settings = get_settings()
    if not settings.google_client_id:
        raise GoogleAuthError("GOOGLE_CLIENT_ID is not configured on this server")

    verifier, challenge = generate_pkce_pair()
    requested_scopes = scopes or list(DEFAULT_OAUTH_SCOPES)
    state_payload: dict[str, Any] = {
        "uid": str(user_id),
        "cv": verifier,
        "scopes": requested_scopes,
        "pid": str(property_id) if property_id else None,
        "iat": int(time.time()),
        "nonce": secrets.token_hex(12),
    }
    state_token = encrypt_json(
        state_payload,
        settings.echo_master_key,
        aad=f"google_oauth_state:{user_id}",
    )

    ensure_google_https_url(GOOGLE_AUTH_URL)
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_oauth_redirect_uri,
        "response_type": "code",
        "scope": " ".join(requested_scopes),
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state_token,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}", state_token


def verify_oauth_state(
    state_token: str,
    user_id: uuid.UUID,
    *,
    max_age_seconds: int = 900,
) -> dict[str, Any]:
    """Decrypt and validate CSRF OAuth state token bound to `user_id`."""
    settings = get_settings()
    try:
        payload = decrypt_json(
            state_token,
            settings.echo_master_key,
            aad=f"google_oauth_state:{user_id}",
        )
    except CryptoVaultError as exc:
        raise GoogleAuthError("Invalid or tampered OAuth state token") from exc

    if payload.get("uid") != str(user_id):
        raise GoogleAuthError("OAuth state user mismatch")
    iat = int(payload.get("iat") or 0)
    if int(time.time()) - iat > max_age_seconds:
        raise GoogleAuthError("OAuth state expired; please retry connecting Google")
    return payload


def _vault_aad(user_id: uuid.UUID) -> str:
    return f"google_vault:{user_id}"


def encrypt_connection_credentials(user_id: uuid.UUID, payload: dict[str, Any]) -> str:
    """Encrypt Google credentials dictionary bound to owning `user_id`."""
    settings = get_settings()
    return encrypt_json(payload, settings.echo_master_key, aad=_vault_aad(user_id))


def decrypt_connection_credentials(connection: GoogleConnection) -> dict[str, Any]:
    """Decrypt stored credentials for a `GoogleConnection`."""
    settings = get_settings()
    return decrypt_json(
        connection.encrypted_credentials,
        settings.echo_master_key,
        aad=_vault_aad(connection.user_id),
    )


async def exchange_oauth_code(
    *,
    code: str,
    code_verifier: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Exchange OAuth2 authorization code + PKCE verifier for tokens."""
    settings = get_settings()
    ensure_google_https_url(GOOGLE_TOKEN_URL)

    data = {
        "code": code,
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret,
        "redirect_uri": settings.google_oauth_redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    }
    async with httpx.AsyncClient(timeout=15.0, transport=transport, verify=True) as client:
        resp = await client.post(GOOGLE_TOKEN_URL, data=data)
        if resp.status_code >= 400:
            body_err = redact_secrets(resp.text[:240])
            raise GoogleAuthError(f"OAuth token exchange failed ({resp.status_code}): {body_err}")
        token_data = resp.json()

        email: str | None = None
        access_token = token_data.get("access_token")
        if access_token:
            ensure_google_https_url(GOOGLE_USERINFO_URL)
            info_resp = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if info_resp.status_code == 200:
                raw_email = info_resp.json().get("email")
                if isinstance(raw_email, str):
                    email = raw_email

    expires_in = int(token_data.get("expires_in") or 3600)
    expires_at = (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat()
    granted = str(token_data.get("scope", "")).split()

    return {
        "access_token": token_data.get("access_token"),
        "refresh_token": token_data.get("refresh_token"),
        "token_type": token_data.get("token_type", "Bearer"),
        "expires_at": expires_at,
        "scopes_granted": granted,
        "google_email": email,
    }


def validate_service_account_json(raw_json_str: str) -> dict[str, Any]:
    """Validate uploaded Google Service Account JSON payload."""
    try:
        data = json.loads(raw_json_str)
    except json.JSONDecodeError as exc:
        raise GoogleAuthError("Uploaded Service Account file is not valid JSON") from exc

    if not isinstance(data, dict) or data.get("type") != "service_account":
        raise GoogleAuthError("JSON must have type='service_account'")

    for field in ("client_email", "private_key", "token_uri"):
        val = data.get(field)
        if not isinstance(val, str) or not val.strip():
            raise GoogleAuthError(f"Service Account JSON missing required field '{field}'")

    token_uri = data["token_uri"].strip()
    ensure_google_https_url(token_uri)
    if "BEGIN PRIVATE KEY" not in data["private_key"]:
        raise GoogleAuthError("Service Account private_key is not valid PEM format")
    return data


async def _fetch_service_account_access_token(
    sa_payload: dict[str, Any],
    scopes: list[str],
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[str, str]:
    now = int(time.time())
    token_uri = str(sa_payload.get("token_uri") or GOOGLE_TOKEN_URL)
    ensure_google_https_url(token_uri)
    claim_set = {
        "iss": sa_payload["client_email"],
        "scope": " ".join(scopes),
        "aud": token_uri,
        "iat": now,
        "exp": now + 3600,
    }
    assertion = jwt.encode(claim_set, sa_payload["private_key"], algorithm="RS256")
    async with httpx.AsyncClient(timeout=15.0, transport=transport, verify=True) as client:
        resp = await client.post(
            token_uri,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
        )
        if resp.status_code >= 400:
            raise GoogleAuthError(
                f"Service Account token exchange failed ({resp.status_code}): "
                f"{redact_secrets(resp.text[:200])}"
            )
        token_json = resp.json()
    access_token = str(token_json.get("access_token") or "")
    if not access_token:
        raise GoogleAuthError("Service Account response did not contain access_token")
    expires_in = int(token_json.get("expires_in") or 3600)
    expires_at = (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat()
    return access_token, expires_at


async def get_valid_access_token(
    db: Session,
    connection: GoogleConnection,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str:
    """Return a valid Google access token, auto-refreshing and persisting if expired."""
    if connection.auth_mode == "api_key_only":
        raise GoogleAuthError("API-key-only connection does not support OAuth access tokens")

    creds = decrypt_connection_credentials(connection)
    cached_token = creds.get("access_token")
    expires_at_raw = creds.get("expires_at")
    if isinstance(cached_token, str) and cached_token and isinstance(expires_at_raw, str):
        try:
            exp_dt = datetime.fromisoformat(expires_at_raw)
            if exp_dt > datetime.now(UTC) + timedelta(seconds=60):
                return cached_token
        except ValueError:
            pass

    if connection.auth_mode == "service_account":
        scopes = connection.scopes_granted or [GSC_READONLY_SCOPE, GA4_READONLY_SCOPE]
        new_token, new_exp = await _fetch_service_account_access_token(
            creds, scopes, transport=transport
        )
        creds["access_token"] = new_token
        creds["expires_at"] = new_exp
        connection.encrypted_credentials = encrypt_connection_credentials(connection.user_id, creds)
        connection.status = "active"
        db.commit()
        return new_token

    # OAuth2 refresh flow
    refresh_token = creds.get("refresh_token")
    if not isinstance(refresh_token, str) or not refresh_token:
        connection.status = "expired"
        db.commit()
        raise GoogleAuthError("Google OAuth refresh token missing; please reconnect", revoked=True)

    settings = get_settings()
    ensure_google_https_url(GOOGLE_TOKEN_URL)
    async with httpx.AsyncClient(timeout=15.0, transport=transport, verify=True) as client:
        resp = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
    if resp.status_code >= 400:
        body_text = resp.text
        is_revoked = "invalid_grant" in body_text.lower()
        connection.status = "revoked" if is_revoked else "error"
        db.commit()
        raise GoogleAuthError(
            f"Google token refresh failed ({resp.status_code}): {redact_secrets(body_text[:180])}",
            revoked=is_revoked,
        )

    token_json = resp.json()
    new_access = str(token_json.get("access_token") or "")
    if not new_access:
        raise GoogleAuthError("Google refresh response omitted access_token")
    expires_in = int(token_json.get("expires_in") or 3600)
    creds["access_token"] = new_access
    creds["expires_at"] = (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat()
    connection.encrypted_credentials = encrypt_connection_credentials(connection.user_id, creds)
    connection.status = "active"
    db.commit()
    return new_access
