"""Unit & API integration tests for Google OAuth2 PKCE, Service Account & Vault (Module 3.1)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, get_session_factory, reset_engine
from app.main import create_app
from app.models.entities import GoogleConnection, User
from app.services.google.oauth import (
    ADS_SCOPE,
    GA4_READONLY_SCOPE,
    GSC_READONLY_SCOPE,
    GoogleAuthError,
    build_oauth_authorization_url,
    decrypt_connection_credentials,
    detect_credential_tier,
    encrypt_connection_credentials,
    ensure_google_https_url,
    exchange_oauth_code,
    get_valid_access_token,
    validate_service_account_json,
    verify_oauth_state,
)


def _generate_test_pem() -> str:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return pem_bytes.decode("ascii")


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_google.db"
    monkeypatch.setenv("ECHO_DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("ECHO_ENV", "test")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "GOCSPX-test-secret-123456")
    get_settings.cache_clear()
    reset_engine()

    engine = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(engine)
    engine.dispose()

    app = create_app()
    with TestClient(app) as client:
        yield client

    reset_engine()
    get_settings.cache_clear()


def test_credential_tier_and_host_allowlist() -> None:
    assert detect_credential_tier("api_key_only", []) == 0
    assert detect_credential_tier("oauth2", [GSC_READONLY_SCOPE]) == 1
    assert detect_credential_tier("oauth2", [GSC_READONLY_SCOPE, GA4_READONLY_SCOPE]) == 2
    assert detect_credential_tier("oauth2", [ADS_SCOPE]) == 3

    ensure_google_https_url("https://oauth2.googleapis.com/token")
    with pytest.raises(GoogleAuthError):
        ensure_google_https_url("http://oauth2.googleapis.com/token")
    with pytest.raises(GoogleAuthError):
        ensure_google_https_url("https://evil.example.com/token")


async def test_pkce_state_exchange_refresh_and_revocation(api_client: TestClient) -> None:
    uid = uuid.uuid4()
    other_uid = uuid.uuid4()

    auth_url, state = build_oauth_authorization_url(user_id=uid)
    qs = parse_qs(urlparse(auth_url).query)
    assert qs["code_challenge_method"] == ["S256"]
    assert qs["access_type"] == ["offline"]

    decoded = verify_oauth_state(state, uid)
    assert decoded["uid"] == str(uid)
    with pytest.raises(GoogleAuthError):
        verify_oauth_state(state, other_uid)
    with pytest.raises(GoogleAuthError):
        verify_oauth_state("tampered-state", uid)

    def oauth_handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(
                200,
                json={
                    "access_token": "ya29.fresh_access_token",
                    "refresh_token": "1//refresh_token_secret",
                    "expires_in": 3600,
                    "scope": f"{GSC_READONLY_SCOPE} {GA4_READONLY_SCOPE}",
                },
            )
        if request.url.host == "www.googleapis.com":
            return httpx.Response(200, json={"email": "owner@example.com"})
        return httpx.Response(404)

    bundle = await exchange_oauth_code(
        code="auth-code-123",
        code_verifier=str(decoded["cv"]),
        transport=httpx.MockTransport(oauth_handler),
    )
    assert bundle["google_email"] == "owner@example.com"
    assert bundle["access_token"] == "ya29.fresh_access_token"

    # Test auto-refresh and invalid_grant revocation in DB
    factory = get_session_factory()
    db = factory()
    try:
        user = User(
            id=uid,
            email="vault@example.com",
            full_name="Vault",
            password_hash="hashed",
        )
        db.add(user)
        db.flush()
        expired_iso = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
        conn = GoogleConnection(
            user_id=uid,
            google_email="owner@example.com",
            auth_mode="oauth2",
            encrypted_credentials=encrypt_connection_credentials(
                uid,
                {
                    "access_token": "ya29.old",
                    "refresh_token": "1//supersecretrefreshtoken",
                    "expires_at": expired_iso,
                },
            ),
            scopes_granted=[GSC_READONLY_SCOPE],
            credential_tier=1,
            status="active",
        )
        db.add(conn)
        db.commit()
        db.refresh(conn)

        refreshed = await get_valid_access_token(
            db, conn, transport=httpx.MockTransport(oauth_handler)
        )
        assert refreshed == "ya29.fresh_access_token"
        assert decrypt_connection_credentials(conn)["access_token"] == "ya29.fresh_access_token"

        # Force expired again and simulate invalid_grant revocation
        creds = decrypt_connection_credentials(conn)
        creds["expires_at"] = expired_iso
        conn.encrypted_credentials = encrypt_connection_credentials(uid, creds)
        db.commit()

        def revoked_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                400,
                json={"error": "invalid_grant", "refresh_token": "1//supersecretrefreshtoken"},
            )

        with pytest.raises(GoogleAuthError) as exc_info:
            await get_valid_access_token(db, conn, transport=httpx.MockTransport(revoked_handler))
        assert exc_info.value.revoked is True
        assert "1//supersecretrefreshtoken" not in str(exc_info.value)
        db.refresh(conn)
        assert conn.status == "revoked"
    finally:
        db.close()


async def test_service_account_validation_and_token_exchange(api_client: TestClient) -> None:
    pem = _generate_test_pem()
    sa_obj = {
        "type": "service_account",
        "client_email": "echo@test-proj.iam.gserviceaccount.com",
        "private_key": pem,
        "token_uri": "https://oauth2.googleapis.com/token",
    }
    validated = validate_service_account_json(json.dumps(sa_obj))
    assert validated["client_email"] == sa_obj["client_email"]

    with pytest.raises(GoogleAuthError):
        validate_service_account_json(json.dumps({**sa_obj, "token_uri": "http://evil.com/token"}))

    factory = get_session_factory()
    db = factory()
    try:
        uid = uuid.uuid4()
        db.add(User(id=uid, email="sa@example.com", full_name="SA", password_hash="x"))
        db.flush()
        conn = GoogleConnection(
            user_id=uid,
            google_email=sa_obj["client_email"],
            auth_mode="service_account",
            encrypted_credentials=encrypt_connection_credentials(uid, sa_obj),
            scopes_granted=[GSC_READONLY_SCOPE, GA4_READONLY_SCOPE],
            credential_tier=2,
            status="active",
        )
        db.add(conn)
        db.commit()
        db.refresh(conn)

        def sa_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"access_token": "ya29.sa_token", "expires_in": 3600})

        token = await get_valid_access_token(db, conn, transport=httpx.MockTransport(sa_handler))
        assert token == "ya29.sa_token"
    finally:
        db.close()


def test_google_vault_api_endpoints_and_redaction(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={"email": "guser@example.com", "full_name": "GUser", "password": "StrongPassword!1"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Start OAuth
    start_res = api_client.post("/api/v1/google/oauth/start", headers=headers)
    assert start_res.status_code == 200
    state = start_res.json()["state"]

    # Cancelled OAuth handled calmly
    cancel_res = api_client.get(
        f"/api/v1/google/oauth/callback?state={state}&error=access_denied", headers=headers
    )
    assert cancel_res.status_code == 400
    assert "full crawl mode" in cancel_res.json()["detail"]

    # Mock exchange_oauth_code for callback happy path
    async def fake_exchange(**kwargs: Any) -> dict[str, Any]:
        return {
            "access_token": "ya29.cb_token",
            "refresh_token": "1//cb_refresh",
            "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            "scopes_granted": [GSC_READONLY_SCOPE, GA4_READONLY_SCOPE],
            "google_email": "guser@gmail.com",
        }

    monkeypatch.setattr("app.api.v1.google.exchange_oauth_code", fake_exchange)
    cb_res = api_client.get(
        f"/api/v1/google/oauth/callback?state={state}&code=ok-code", headers=headers
    )
    assert cb_res.status_code == 200
    cb_body = cb_res.json()
    assert cb_body["credential_tier"] == 2
    assert "encrypted_credentials" not in cb_body
    assert "ya29." not in json.dumps(cb_body)

    # API Key store (Tier 0)
    key_res = api_client.post(
        "/api/v1/google/api-key",
        headers=headers,
        json={"api_key": "AIzaSyTestSecretKey1234567890", "label": "PSI Key"},
    )
    assert key_res.status_code == 201
    assert key_res.json()["credential_tier"] == 0
    assert "AIza" not in json.dumps(key_res.json())

    # Service account store (Tier 2)
    pem = _generate_test_pem()
    sa_res = api_client.post(
        "/api/v1/google/service-account",
        headers=headers,
        json={
            "service_account_json": json.dumps(
                {
                    "type": "service_account",
                    "client_email": "bot@proj.iam.gserviceaccount.com",
                    "private_key": pem,
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            )
        },
    )
    assert sa_res.status_code == 201
    assert sa_res.json()["credential_tier"] == 2

    # List & Delete
    list_res = api_client.get("/api/v1/google/connections", headers=headers)
    assert len(list_res.json()) == 3
    del_res = api_client.delete(
        f"/api/v1/google/connections/{key_res.json()['id']}", headers=headers
    )
    assert del_res.status_code == 204
