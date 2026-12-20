"""Unit & API tests for psi_client.py and crux_client.py (Module 3.4)."""

from __future__ import annotations

import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, reset_engine
from app.main import create_app
from app.services.google.crux_client import query_crux_history
from app.services.google.psi_client import PsiApiError, run_pagespeed_insights


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_psi_crux.db"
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


async def test_psi_v5_extracts_cwv_and_agentic_fraction() -> None:
    def psi_handler(request: httpx.Request) -> httpx.Response:
        if "fail" in str(request.url):
            return httpx.Response(
                400, text="Bad request for ?key=AIzaSySecretKey1234567890"
            )
        return httpx.Response(
            200,
            json={
                "loadingExperience": {
                    "metrics": {
                        "LARGEST_CONTENTFUL_PAINT_MS": {"percentile": 2100},
                        "INTERACTION_TO_NEXT_PAINT": {"percentile": 160},
                        "CUMULATIVE_LAYOUT_SHIFT_SCORE": {"percentile": 5},
                    }
                },
                "lighthouseResult": {
                    "categories": {
                        "performance": {"score": 0.92},
                        "accessibility": {"score": 0.98},
                        "seo": {"score": 0.95},
                        "best-practices": {"score": 0.9},
                        "agentic-browsing": {
                            "auditRefs": [
                                {"id": "a1"},
                                {"id": "a2"},
                                {"id": "a3"},
                            ]
                        },
                    },
                    "audits": {
                        "largest-contentful-paint": {"numericValue": 2050.4},
                        "cumulative-layout-shift": {"numericValue": 0.042},
                        "total-blocking-time": {"numericValue": 110.0},
                        "a1": {"score": 1.0},
                        "a2": {"score": 1.0},
                        "a3": {"score": 0.0},
                    },
                },
            },
        )

    transport = httpx.MockTransport(psi_handler)
    res = await run_pagespeed_insights(
        "https://example.com/",
        strategy="mobile",
        api_key="AIzaSySecretKey1234567890",
        transport=transport,
    )
    assert res["categories"]["performance"] == 92.0
    assert res["field_cwv"] == {"lcp_ms": 2100.0, "inp_ms": 160.0, "cls": 0.05}
    assert res["agentic_browsing_fraction"] == "2/3"
    assert "FID" not in json.dumps(res)

    with pytest.raises(PsiApiError) as exc_info:
        await run_pagespeed_insights(
            "https://example.com/fail",
            api_key="AIzaSySecretKey1234567890",
            transport=transport,
        )
    assert "AIzaSySecretKey1234567890" not in str(exc_info.value)


async def test_crux_25_week_history_and_404_fallback() -> None:
    def crux_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if body.get("origin") == "https://smallsite.example":
            return httpx.Response(404, json={"error": {"message": "data not found"}})
        return httpx.Response(
            200,
            json={
                "record": {
                    "collectionPeriods": [
                        {
                            "firstDate": {"year": 2026, "month": 11, "day": 1},
                            "lastDate": {"year": 2026, "month": 11, "day": 28},
                        },
                        {
                            "firstDate": {"year": 2026, "month": 11, "day": 8},
                            "lastDate": {"year": 2026, "month": 12, "day": 5},
                        },
                    ],
                    "metrics": {
                        "largest_contentful_paint": {
                            "percentilesTimeseries": {"p75s": [2400, 2150]}
                        },
                        "interaction_to_next_paint": {
                            "percentilesTimeseries": {"p75s": [180, 155]}
                        },
                        "cumulative_layout_shift": {
                            "percentilesTimeseries": {"p75s": ["0.08", "0.05"]}
                        },
                    },
                }
            },
        )

    transport = httpx.MockTransport(crux_handler)
    ok = await query_crux_history(
        api_key="AIzaTest", origin="https://example.com", transport=transport
    )
    assert ok["available"] is True
    assert ok["weeks_count"] == 2
    assert ok["latest"]["lcp_ms"] == 2150.0
    assert ok["latest"]["inp_ms"] == 155.0
    assert ok["latest"]["cls"] == 0.05

    missing = await query_crux_history(
        api_key="AIzaTest", origin="https://smallsite.example", transport=transport
    )
    assert missing["available"] is False
    assert missing["weeks_count"] == 0


def test_psi_and_crux_api_endpoints(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={"email": "psi@example.com", "full_name": "PSI", "password": "StrongPassword!1"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # CrUX without API key returns calm 400
    no_key = api_client.get(
        "/api/v1/google/crux-history?origin=https://example.com", headers=headers
    )
    assert no_key.status_code == 400

    # Store Tier 0 API Key
    api_client.post(
        "/api/v1/google/api-key",
        headers=headers,
        json={"api_key": "AIzaSyTestKeyForEndpoints12345"},
    )

    async def fake_psi(url: str, **kwargs: Any) -> dict[str, Any]:
        return {
            "url": url,
            "strategy": "mobile",
            "categories": {"performance": 91.0},
            "field_cwv": {"lcp_ms": 2200.0, "inp_ms": 140.0, "cls": 0.04},
            "agentic_browsing_fraction": "4/5",
        }

    async def fake_crux(**kwargs: Any) -> dict[str, Any]:
        return {"available": True, "weeks_count": 25, "weeks": []}

    monkeypatch.setattr("app.api.v1.google.run_pagespeed_insights", fake_psi)
    monkeypatch.setattr("app.api.v1.google.query_crux_history", fake_crux)

    psi_res = api_client.get(
        "/api/v1/google/psi?url=https://example.com/&strategy=mobile", headers=headers
    )
    assert psi_res.status_code == 200
    assert psi_res.json()["agentic_browsing_fraction"] == "4/5"

    crux_res = api_client.get(
        "/api/v1/google/crux-history?origin=https://example.com", headers=headers
    )
    assert crux_res.status_code == 200
    assert crux_res.json()["weeks_count"] == 25
