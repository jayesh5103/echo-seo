"""Unit & API integration tests for ga4_client.py and GA4 endpoints (Module 3.3)."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, get_session_factory, reset_engine
from app.main import create_app
from app.models.entities import AuditRun, CrawledPage, Property
from app.services.google.ga4_client import (
    GA4_AI_CHANNEL_CAVEAT,
    build_landing_page_correlation,
    classify_ga4_channel,
    is_ga4_cache_fresh,
    list_ga4_properties,
    persist_ga4_daily_rows,
    run_ga4_report,
)
from app.services.google.gsc_client import persist_gsc_daily_rows


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_ga4.db"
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


def test_classify_ga4_channel() -> None:
    assert classify_ga4_channel("Referral", "chatgpt.com / referral") == "AI Assistants"
    assert classify_ga4_channel("Referral", "perplexity.ai / referral") == "AI Assistants"
    assert classify_ga4_channel("AI Assistants", "claude.ai / ai-assistant") == "AI Assistants"
    assert classify_ga4_channel("Organic Search", "google / organic") == "Organic Search"


async def test_ga4_admin_and_data_api_clients() -> None:
    def ga4_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1beta/accountSummaries":
            return httpx.Response(
                200,
                json={
                    "accountSummaries": [
                        {
                            "displayName": "Echo Account",
                            "propertySummaries": [
                                {"property": "properties/987654", "displayName": "Echo Blog"}
                            ],
                        }
                    ]
                },
            )
        if request.url.path == "/v1beta/properties/987654:runReport":
            return httpx.Response(
                200,
                json={
                    "dimensionHeaders": [
                        {"name": "date"},
                        {"name": "landingPagePlusQueryString"},
                        {"name": "sessionDefaultChannelGroup"},
                        {"name": "sessionSourceMedium"},
                    ],
                    "metricHeaders": [
                        {"name": "sessions"},
                        {"name": "activeUsers"},
                        {"name": "engagementRate"},
                        {"name": "bounceRate"},
                        {"name": "conversions"},
                    ],
                    "rows": [
                        {
                            "dimensionValues": [
                                {"value": "20261215"},
                                {"value": "/blog/aeo-guide"},
                                {"value": "Referral"},
                                {"value": "chatgpt.com / referral"},
                            ],
                            "metricValues": [
                                {"value": "120"},
                                {"value": "95"},
                                {"value": "0.78"},
                                {"value": "0.22"},
                                {"value": "8"},
                            ],
                        }
                    ],
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(ga4_handler)
    props = await list_ga4_properties("ya29.test", transport=transport)
    assert props == [
        {
            "ga4_property_id": "properties/987654",
            "display_name": "Echo Blog",
            "account_name": "Echo Account",
        }
    ]

    report = await run_ga4_report(
        "ya29.test",
        "987654",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 18),
        transport=transport,
    )
    assert report["ga4_property_id"] == "properties/987654"
    assert report["rows"][0]["sessions"] == 120
    assert report["caveat"] == GA4_AI_CHANNEL_CAVEAT


def test_ga4_persistence_correlation_and_api_endpoints(api_client: TestClient) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={"email": "ga4@example.com", "full_name": "GA4", "password": "StrongPassword!1"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    prop_res = api_client.post(
        "/api/v1/properties",
        headers=headers,
        json={
            "name": "Blog Property",
            "root_url": "https://example.com",
            "ga4_property_id": "properties/987654",
        },
    )
    prop_id = uuid.UUID(prop_res.json()["id"])

    factory = get_session_factory()
    db = factory()
    try:
        prop = db.get(Property, prop_id)
        assert prop is not None
        today = datetime.now(UTC).date()

        assert is_ga4_cache_fresh(db, prop_id) is False
        saved = persist_ga4_daily_rows(
            db,
            prop_id,
            [
                {
                    "date": today.strftime("%Y%m%d"),
                    "landingPagePlusQueryString": "/blog/aeo-guide?utm_source=x",
                    "sessionDefaultChannelGroup": "Referral",
                    "sessionSourceMedium": "chatgpt.com / referral",
                    "sessions": 150,
                    "activeUsers": 120,
                    "engagementRate": 0.72,
                    "bounceRate": 0.28,
                    "conversions": 6,
                }
            ],
            start_date=today - timedelta(days=28),
            end_date=today,
        )
        assert saved == 1
        assert is_ga4_cache_fresh(db, prop_id) is True

        persist_gsc_daily_rows(
            db,
            prop_id,
            [
                {
                    "keys": [today.isoformat(), "aeo guide", "https://example.com/blog/aeo-guide"],
                    "clicks": 90,
                    "impressions": 1500,
                    "ctr": 0.06,
                    "position": 4.2,
                }
            ],
            start_date=today - timedelta(days=28),
            end_date=today,
            dimensions=["date", "query", "page"],
        )

        run = AuditRun(
            property_id=prop_id,
            target_url="https://example.com/",
            audit_scope="full",
            status="completed",
            progress_pct=100,
            completed_at=datetime.now(UTC),
        )
        db.add(run)
        db.flush()
        db.add(
            CrawledPage(
                audit_run_id=run.id,
                url="https://example.com/blog/aeo-guide",
                url_hash="abc123",
                depth=1,
                seo_metrics_json={"score": 88.0},
                aeo_metrics_json={"score": 91.0},
                geo_metrics_json={"score": 84.0},
                wcag_metrics_json={"score": 76.0},
            )
        )
        db.commit()

        corr = build_landing_page_correlation(db, prop_id, days=28)
        assert len(corr) == 1
        assert corr[0]["path"] == "/blog/aeo-guide"
        assert corr[0]["ga4_ai_sessions"] == 150
        assert corr[0]["gsc_clicks"] == 90
        assert corr[0]["wcag_score"] == 76.0
    finally:
        db.close()

    ga4_res = api_client.get(f"/api/v1/google/ga4/analytics?property_id={prop_id}", headers=headers)
    assert ga4_res.status_code == 200
    assert ga4_res.json()["channel_totals"]["AI Assistants"]["sessions"] == 150
    assert "AI Overviews" in ga4_res.json()["caveat"]

    corr_res = api_client.get(
        f"/api/v1/google/ga4/correlation?property_id={prop_id}", headers=headers
    )
    assert corr_res.status_code == 200
    assert corr_res.json()["rows"][0]["geo_score"] == 84.0
