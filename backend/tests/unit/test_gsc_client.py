"""Unit & integration tests for gsc_client.py and GSC API endpoints (Module 3.2)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, get_session_factory, reset_engine
from app.main import create_app
from app.models.entities import GoogleConnection, Property
from app.services.google.gsc_client import (
    GscApiError,
    check_gsc_logging_caveat,
    detect_quick_wins,
    inspect_gsc_url,
    is_gsc_cache_fresh,
    list_gsc_sitemaps,
    list_gsc_sites,
    persist_gsc_daily_rows,
    query_search_analytics,
)
from app.services.google.oauth import GSC_READONLY_SCOPE, encrypt_connection_credentials


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_gsc.db"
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


def test_gsc_logging_caveat_and_quick_wins() -> None:
    overlap = check_gsc_logging_caveat(date(2026, 4, 1), date(2026, 5, 1))
    assert overlap["has_logging_caveat"] is True
    assert "2025-05-13" in overlap["message"]

    clean = check_gsc_logging_caveat(date(2026, 11, 1), date(2026, 11, 28))
    assert clean["has_logging_caveat"] is False

    wins = detect_quick_wins(
        [
            {
                "query_text": "seo audit tool",
                "page_url": "https://example.com/audit",
                "clicks": 10,
                "impressions": 1000,
                "ctr": 0.01,
                "position": 6.4,
            },
            {
                "query_text": "brand name",
                "page_url": "https://example.com/",
                "clicks": 500,
                "impressions": 1000,
                "ctr": 0.50,
                "position": 1.1,
            },
        ]
    )
    assert len(wins) == 1
    assert wins[0]["query"] == "seo audit tool"
    assert wins[0]["potential_extra_clicks"] == 30


async def test_gsc_client_pagination_totals_inspection_and_rate_limit() -> None:
    call_log: list[dict[str, Any]] = []

    def gsc_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/webmasters/v3/sites":
            return httpx.Response(
                200,
                json={
                    "siteEntry": [
                        {"siteUrl": "sc-domain:example.com", "permissionLevel": "siteOwner"}
                    ]
                },
            )
        if path.endswith("/searchAnalytics/query"):
            payload = json.loads(request.content.decode("utf-8"))
            call_log.append(payload)
            if "dimensions" not in payload:
                return httpx.Response(
                    200,
                    json={
                        "rows": [
                            {"clicks": 250, "impressions": 5000, "ctr": 0.05, "position": 7.2}
                        ]
                    },
                )
            start_row = payload.get("startRow", 0)
            if start_row == 0:
                return httpx.Response(
                    200,
                    json={
                        "rows": [
                            {
                                "keys": ["2026-12-01", "q1", "https://example.com/1"],
                                "clicks": 10,
                                "impressions": 400,
                                "ctr": 0.025,
                                "position": 5.2,
                            },
                            {
                                "keys": ["2026-12-01", "q2", "https://example.com/2"],
                                "clicks": 5,
                                "impressions": 200,
                                "ctr": 0.025,
                                "position": 8.0,
                            },
                        ]
                    },
                )
            return httpx.Response(
                200,
                json={
                    "rows": [
                        {
                            "keys": ["2026-12-02", "q3", "https://example.com/3"],
                            "clicks": 3,
                            "impressions": 100,
                            "ctr": 0.03,
                            "position": 9.1,
                        }
                    ]
                },
            )
        if path == "/v1/urlInspection/index:inspect":
            return httpx.Response(
                200,
                json={
                    "inspectionResult": {
                        "indexStatusResult": {
                            "verdict": "PASS",
                            "coverageState": "Submitted and indexed",
                            "googleCanonical": "https://example.com/",
                            "userCanonical": "https://example.com/",
                        }
                    }
                },
            )
        if path.endswith("/sitemaps"):
            return httpx.Response(
                200,
                json={"sitemap": [{"path": "https://example.com/sitemap.xml", "errors": 0}]},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(gsc_handler)
    sites = await list_gsc_sites("ya29.test", transport=transport)
    assert sites == [{"site_url": "sc-domain:example.com", "permission_level": "siteOwner"}]

    analytics = await query_search_analytics(
        "ya29.test",
        "sc-domain:example.com",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 10),
        row_limit=2,
        transport=transport,
    )
    assert len(analytics["rows"]) == 3
    assert analytics["totals"]["clicks"] == 250.0
    assert call_log[0].get("dimensions") is None

    insp = await inspect_gsc_url(
        "ya29.test", "sc-domain:example.com", "https://example.com/", transport=transport
    )
    assert insp["verdict"] == "PASS"

    sms = await list_gsc_sitemaps("ya29.test", "sc-domain:example.com", transport=transport)
    assert sms[0]["path"] == "https://example.com/sitemap.xml"

    # 429 rate-limit raises GscApiError
    def rate_limit_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="Rate Limit Exceeded")

    with pytest.raises(GscApiError) as exc_info:
        await list_gsc_sites("ya29.test", transport=httpx.MockTransport(rate_limit_handler))
    assert exc_info.value.status_code == 429


def test_gsc_db_cache_and_api_endpoints(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={"email": "gsc@example.com", "full_name": "GSC", "password": "StrongPassword!1"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    prop_res = api_client.post(
        "/api/v1/properties",
        headers=headers,
        json={
            "name": "GSC Site",
            "root_url": "https://example.com",
            "gsc_property_uri": "sc-domain:example.com",
        },
    )
    prop_id = uuid.UUID(prop_res.json()["id"])

    factory = get_session_factory()
    db = factory()
    try:
        prop = db.get(Property, prop_id)
        assert prop is not None
        conn = GoogleConnection(
            user_id=prop.user_id,
            google_email="gsc@example.com",
            auth_mode="oauth2",
            encrypted_credentials=encrypt_connection_credentials(
                prop.user_id,
                {
                    "access_token": "ya29.valid",
                    "refresh_token": "1//ref",
                    "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
                },
            ),
            scopes_granted=[GSC_READONLY_SCOPE],
            credential_tier=1,
            status="active",
        )
        db.add(conn)
        db.commit()

        assert is_gsc_cache_fresh(db, prop_id) is False
        today = datetime.now(UTC).date()
        saved = persist_gsc_daily_rows(
            db,
            prop_id,
            [
                {
                    "keys": [today.isoformat(), "quick win query", "https://example.com/post"],
                    "clicks": 12,
                    "impressions": 600,
                    "ctr": 0.02,
                    "position": 5.5,
                }
            ],
            start_date=today - timedelta(days=28),
            end_date=today,
            dimensions=["date", "query", "page"],
        )
        assert saved == 1
        assert is_gsc_cache_fresh(db, prop_id) is True
    finally:
        db.close()

    # Read cached analytics via API (no network call)
    cached_res = api_client.get(
        f"/api/v1/google/gsc/analytics?property_id={prop_id}", headers=headers
    )
    assert cached_res.status_code == 200
    body = cached_res.json()
    assert body["rows_count"] == 1
    assert len(body["quick_wins"]) == 1
    assert body["quick_wins"][0]["query"] == "quick win query"

    # Sync uses cache unless force_refresh=True
    sync_cached = api_client.post(
        "/api/v1/google/gsc/sync",
        headers=headers,
        json={"property_id": str(prop_id), "days": 28, "force_refresh": False},
    )
    assert sync_cached.status_code == 200
    assert sync_cached.json()["rows_count"] == 1

    # Mock list_gsc_sites on API endpoint
    async def fake_sites(token: str) -> list[dict[str, str]]:
        return [{"site_url": "sc-domain:example.com", "permission_level": "siteOwner"}]

    monkeypatch.setattr("app.api.v1.google.list_gsc_sites", fake_sites)
    sites_res = api_client.get("/api/v1/google/gsc/sites", headers=headers)
    assert sites_res.status_code == 200
    assert sites_res.json()[0]["site_url"] == "sc-domain:example.com"
