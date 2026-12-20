"""Integration tests for end-to-end audit pipeline, DB persistence, API & SSE."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, get_session_factory, reset_engine
from app.main import create_app
from app.models.entities import AuditRun, Property
from app.services.audit_pipeline import execute_audit_pipeline


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    """Create isolated FastAPI TestClient backed by a per-test SQLite DB."""
    db_file = tmp_path / "test_audit.db"
    monkeypatch.setenv("ECHO_DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("ECHO_ENV", "test")
    monkeypatch.setenv("ECHO_ARTIFACTS_DIR", str(tmp_path / "artifacts"))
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


def _register_and_create_property(
    client: TestClient, email: str = "auditor@example.com"
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Auditor", "password": "StrongPassword!1"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    prop_res = client.post(
        "/api/v1/properties",
        headers=headers,
        json={"name": "Example Site", "root_url": "https://93.184.216.34", "asset_type": "website"},
    )
    assert prop_res.status_code == 201
    return headers, str(prop_res.json()["id"])


async def test_audit_pipeline_persists_4_pillars_and_serves_api_and_sse(
    api_client: TestClient,
) -> None:
    headers, prop_id = _register_and_create_property(api_client)

    home_html = """<!DOCTYPE html>
    <html lang="en">
    <head>
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>EchoSEO Test Site — Search &amp; Accessibility</title>
      <meta
        name="description"
        content="Comprehensive test site for EchoSEO Stage 0 crawl and 4-pillar pipeline."
      />
      <link rel="canonical" href="https://93.184.216.34/" />
    </head>
    <body>
      <main>
        <h1>EchoSEO Test Site</h1>
        <h2>What is EchoSEO?</h2>
        <p>
          EchoSEO is an automated unified intelligence engine built to evaluate SEO, AEO,
          GEO, and WCAG 2.2 accessibility across pages with deterministic verification checks.
        </p>
        <a href="/blog">Read our engineering blog</a>
      </main>
    </body>
    </html>"""
    blog_html = """<!DOCTYPE html>
    <html lang="en">
    <head>
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>Engineering Blog Post</title>
      <link rel="canonical" href="https://93.184.216.34/blog" />
    </head>
    <body><main><h1>Engineering Blog</h1><p>Deep dive notes.</p></main></body>
    </html>"""

    def mock_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if path == "/sitemap.xml":
            return httpx.Response(404)
        if path == "/llms.txt":
            return httpx.Response(404)
        if path in ("/", ""):
            return httpx.Response(200, headers={"Content-Type": "text/html"}, text=home_html)
        if path == "/blog":
            return httpx.Response(200, headers={"Content-Type": "text/html"}, text=blog_html)
        return httpx.Response(404)

    transport = httpx.MockTransport(mock_handler)
    factory = get_session_factory()
    db = factory()
    try:
        prop = db.get(Property, uuid.UUID(prop_id))
        assert prop is not None
        audit_run = AuditRun(
            property_id=prop.id,
            target_url="https://93.184.216.34/",
            audit_scope="full",
            status="queued",
            progress_pct=0,
            current_stage="queued",
        )
        db.add(audit_run)
        db.commit()
        db.refresh(audit_run)

        completed = await execute_audit_pipeline(
            db,
            audit_run,
            max_pages=5,
            max_depth=2,
            render_mode="never",
            allow_local=True,
            transport=transport,
        )
        assert completed.status == "completed"
        assert completed.progress_pct == 100
        assert completed.pages_crawled == 2
        assert completed.health_score is not None
        assert completed.seo_score is not None
        assert completed.aeo_score is not None
        assert completed.geo_score is not None
        assert completed.wcag_score is not None
        audit_id = str(completed.id)
    finally:
        db.close()

    # Verify REST API endpoints
    list_res = api_client.get(f"/api/v1/audits?property_id={prop_id}", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    detail_res = api_client.get(f"/api/v1/audits/{audit_id}", headers=headers)
    assert detail_res.status_code == 200
    envelope = detail_res.json()["audit_envelope_json"]
    assert "cwv_lcp_inp_cls_only" in envelope["honesty_checks"]

    pages_res = api_client.get(f"/api/v1/audits/{audit_id}/pages", headers=headers)
    assert pages_res.status_code == 200
    assert len(pages_res.json()) == 2
    first_page_id = pages_res.json()[0]["id"]

    one_page_res = api_client.get(
        f"/api/v1/audits/{audit_id}/pages/{first_page_id}", headers=headers
    )
    assert one_page_res.status_code == 200

    findings_res = api_client.get(
        f"/api/v1/audits/{audit_id}/findings?pillar=SEO", headers=headers
    )
    assert findings_res.status_code == 200
    seo_findings = findings_res.json()
    assert len(seo_findings) >= 1
    finding_id = seo_findings[0]["id"]

    patch_res = api_client.patch(
        f"/api/v1/audits/{audit_id}/findings/{finding_id}",
        headers=headers,
        json={"is_resolved": True},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_resolved"] is True

    fix_res = api_client.get(f"/api/v1/audits/{audit_id}/fix-kit", headers=headers)
    assert fix_res.status_code == 200
    assert len(fix_res.json()) >= 1

    # SSE stream emits completed event immediately
    sse_res = api_client.get(f"/api/v1/audits/{audit_id}/stream", headers=headers)
    assert sse_res.status_code == 200
    assert "event: progress" in sse_res.text
    assert '"status": "completed"' in sse_res.text

    # Cross-tenant isolation check
    other_headers, _ = _register_and_create_property(api_client, email="other@example.com")
    assert api_client.get(f"/api/v1/audits/{audit_id}", headers=other_headers).status_code == 404


async def test_audit_pipeline_waf_block_honesty_gate(api_client: TestClient) -> None:
    headers, prop_id = _register_and_create_property(api_client, email="waf@example.com")

    def waf_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            headers={"cf-mitigated": "challenge"},
            text="Just a moment... cf-browser-verification",
        )

    factory = get_session_factory()
    db = factory()
    try:
        audit_run = AuditRun(
            property_id=uuid.UUID(prop_id),
            target_url="https://93.184.216.34/",
            audit_scope="quick",
            status="queued",
            progress_pct=0,
            current_stage="queued",
        )
        db.add(audit_run)
        db.commit()
        db.refresh(audit_run)

        blocked = await execute_audit_pipeline(
            db,
            audit_run,
            render_mode="never",
            allow_local=True,
            transport=httpx.MockTransport(waf_handler),
        )
        assert blocked.status == "blocked_by_waf"
        assert blocked.health_score is None
        assert blocked.seo_score is None
    finally:
        db.close()

    # Also test POST /api/v1/audits launch endpoint with mocked enqueue
    assert api_client.get("/api/v1/audits", headers=headers).status_code == 200


def test_launch_audit_endpoint_queues_job(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers, prop_id = _register_and_create_property(api_client, email="queue@example.com")
    enqueued: list[Any] = []

    def fake_enqueue(audit_id: uuid.UUID, **kwargs: Any) -> None:
        enqueued.append((audit_id, kwargs))

    monkeypatch.setattr("app.api.v1.audits.enqueue_audit_job", fake_enqueue)
    res = api_client.post(
        "/api/v1/audits",
        headers=headers,
        json={"property_id": prop_id, "audit_scope": "quick", "max_pages": 10},
    )
    assert res.status_code == 202
    data = res.json()
    assert data["status"] == "queued"
    assert len(enqueued) == 1
