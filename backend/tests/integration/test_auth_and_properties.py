"""Integration tests for Auth and Property CRUD API endpoints."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, reset_engine
from app.main import create_app


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    """Create isolated FastAPI TestClient backed by a per-test SQLite DB."""
    db_file = tmp_path / "test_echo.db"
    monkeypatch.setenv("ECHO_DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("ECHO_ENV", "test")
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


def _register_user(client: TestClient, email: str = "jayesh@example.com") -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Jayesh", "password": "StrongPassword!1"},
    )
    assert res.status_code == 201
    return str(res.json()["access_token"])


def test_auth_register_login_me_and_logout_flow(api_client: TestClient) -> None:
    """Full auth lifecycle works with both cookies and Bearer tokens."""
    reg = api_client.post(
        "/api/v1/auth/register",
        json={"email": "Jayesh@Example.com", "full_name": "Jayesh", "password": "StrongPassword!1"},
    )
    assert reg.status_code == 201
    body = reg.json()
    assert body["user"]["email"] == "jayesh@example.com"
    assert "password_hash" not in body["user"]

    # Duplicate email returns 409
    dup = api_client.post(
        "/api/v1/auth/register",
        json={"email": "jayesh@example.com", "full_name": "Dup", "password": "StrongPassword!1"},
    )
    assert dup.status_code == 409

    # /me succeeds via cookie set during register
    me_cookie = api_client.get("/api/v1/auth/me")
    assert me_cookie.status_code == 200
    assert me_cookie.json()["email"] == "jayesh@example.com"

    # Logout clears cookie
    out = api_client.post("/api/v1/auth/logout")
    assert out.status_code == 204
    assert api_client.get("/api/v1/auth/me").status_code == 401

    # Wrong password rejected
    bad_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "jayesh@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login issues fresh Bearer token
    good_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "jayesh@example.com", "password": "StrongPassword!1"},
    )
    assert good_login.status_code == 200
    token = good_login.json()["access_token"]
    me_bearer = api_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_bearer.status_code == 200


def test_property_crud_and_cross_tenant_isolation(api_client: TestClient) -> None:
    """Property CRUD normalizes URLs, prevents duplicates, and isolates users."""
    token_a = _register_user(api_client, "owner_a@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    create_res = api_client.post(
        "/api/v1/properties",
        headers=headers_a,
        json={
            "name": "My Blog",
            "root_url": "https://Example.COM/blog/",
            "asset_type": "blog",
        },
    )
    assert create_res.status_code == 201
    prop = create_res.json()
    assert prop["root_url"] == "https://example.com/blog"
    assert prop["normalized_domain"] == "example.com"
    assert prop["asset_type"] == "blog"
    prop_id = prop["id"]

    # Duplicate normalized URL returns 409
    dup_res = api_client.post(
        "/api/v1/properties",
        headers=headers_a,
        json={"name": "Same Blog", "root_url": "https://example.com:443/blog"},
    )
    assert dup_res.status_code == 409

    # Invalid URL rejected cleanly
    bad_url = api_client.post(
        "/api/v1/properties",
        headers=headers_a,
        json={"name": "Bad", "root_url": "ftp://example.com"},
    )
    assert bad_url.status_code == 422

    # List & Get
    assert len(api_client.get("/api/v1/properties", headers=headers_a).json()) == 1
    assert api_client.get(f"/api/v1/properties/{prop_id}", headers=headers_a).status_code == 200

    # Update GSC & GA4 bindings
    patch_res = api_client.patch(
        f"/api/v1/properties/{prop_id}",
        headers=headers_a,
        json={
            "name": "Engineering Blog",
            "gsc_property_uri": "sc-domain:example.com",
            "ga4_property_id": "properties/987654321",
        },
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["gsc_property_uri"] == "sc-domain:example.com"
    assert patch_res.json()["ga4_property_id"] == "properties/987654321"

    # Cross-tenant isolation: User B cannot read/update/delete User A's property
    token_b = _register_user(api_client, "owner_b@example.com")
    headers_b = {"Authorization": f"Bearer {token_b}"}
    assert api_client.get(f"/api/v1/properties/{prop_id}", headers=headers_b).status_code == 404
    assert (
        api_client.patch(
            f"/api/v1/properties/{prop_id}", headers=headers_b, json={"name": "Hijack"}
        ).status_code
        == 404
    )
    assert api_client.delete(f"/api/v1/properties/{prop_id}", headers=headers_b).status_code == 404

    # Owner deletes property
    assert api_client.delete(f"/api/v1/properties/{prop_id}", headers=headers_a).status_code == 204
    assert api_client.get(f"/api/v1/properties/{prop_id}", headers=headers_a).status_code == 404
