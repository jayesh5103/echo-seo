"""Unit & API integration tests for Multi-Format Exporters (Module 4.2)."""

from __future__ import annotations

import io
import uuid
import zipfile
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, get_session_factory, reset_engine
from app.main import create_app
from app.models.entities import AuditRun, FixKitItem, Property, User
from app.services.exports.html_workbench import export_html_workbench
from app.services.exports.markdown_exp import (
    export_action_plan_markdown,
    export_full_audit_markdown,
)
from app.services.exports.pdf_exp import export_audit_pdf
from app.services.exports.xlsx_exp import export_audit_xlsx
from app.services.exports.zip_exp import export_fix_kit_zip


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_exports.db"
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


def _sample_envelope() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "audit_id": "audit-123",
        "property_id": "prop-123",
        "target_url": "https://example.com/",
        "status": "completed",
        "scores": {"health": 86.5, "seo": 88.0, "aeo": 82.0, "geo": 84.0, "wcag": 91.0},
        "category_scores": {"technical_seo": 90.0, "performance_cwv": None},
        "effective_weights": {"technical_seo": 1.0},
        "pages": [
            {
                "url": "https://example.com/",
                "status_code": 200,
                "title": "Home <script>alert(1)</script>",
                "canonical_url": "https://example.com/",
                "has_js_gap": False,
            }
        ],
        "findings": [
            {
                "pillar": "SEO",
                "category": "Schema",
                "rule_id": "schema-none-detected",
                "severity": "High",
                "wcag_level": None,
                "title": "Missing JSON-LD <script>alert(1)</script>",
                "evidence": "0 blocks",
                "recommendation": "Add Organization JSON-LD",
                "effort": "Low",
                "surface": "Codebase/CMS",
                "verify_check": "Inspect <head>",
            }
        ],
        "top_priorities": [
            {
                "pillar": "SEO",
                "severity": "High",
                "effort": "Low",
                "surface": "Codebase/CMS",
                "title": "Add Organization JSON-LD",
                "verify_check": "Inspect <head>",
            }
        ],
        "honesty_checks": ["cwv_lcp_inp_cls_only"],
    }


async def test_all_exporter_formats_and_xss_safety() -> None:
    env = _sample_envelope()

    md_full = export_full_audit_markdown(env)
    assert "EchoSEO Audit Report" in md_full
    assert "86.5" in md_full

    md_plan = export_action_plan_markdown(env)
    assert "Prioritized Action Plan" in md_plan

    html_doc = export_html_workbench(env)
    assert "EchoSEO Audit Workbench" in html_doc
    # Raw <script>alert(1)</script> from crawled content must be escaped
    assert "<script>alert(1)</script>" not in html_doc
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_doc

    xlsx_bytes = export_audit_xlsx(env)
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
        names = set(zf.namelist())
        assert "xl/workbook.xml" in names
        assert "xl/worksheets/sheet1.xml" in names
        assert "xl/worksheets/sheet2.xml" in names
        assert "xl/worksheets/sheet3.xml" in names

    pdf_bytes = await export_audit_pdf(env, use_playwright=False)
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf_bytes

    zip_bytes = export_fix_kit_zip(
        env, [{"filename": "01-org.jsonld", "content": '{"@type":"Organization"}'}]
    )
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        z_names = set(zf.namelist())
        expected_files = {
            "audit-data.json",
            "FULL-AUDIT-REPORT.md",
            "ACTION-PLAN.md",
            "audit-workbench.html",
            "fix-kit/01-org.jsonld",
        }
        assert expected_files <= z_names


def test_export_api_endpoints(api_client: TestClient) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={"email": "exp@example.com", "full_name": "Exp", "password": "StrongPassword!1"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    prop_res = api_client.post(
        "/api/v1/properties",
        headers=headers,
        json={"name": "Export Site", "root_url": "https://example.com"},
    )
    prop_id = uuid.UUID(prop_res.json()["id"])

    factory = get_session_factory()
    db = factory()
    try:
        user = db.query(User).filter_by(email="exp@example.com").one()
        prop = db.get(Property, prop_id)
        assert prop is not None and prop.user_id == user.id
        run = AuditRun(
            property_id=prop_id,
            target_url="https://example.com/",
            audit_scope="full",
            status="completed",
            progress_pct=100,
            audit_envelope_json=_sample_envelope(),
        )
        db.add(run)
        db.flush()
        db.add(
            FixKitItem(
                audit_run_id=run.id,
                filename="01-org.jsonld",
                file_type="jsonld",
                target_location="<head>",
                content='{"@type": "Organization"}',
            )
        )
        db.commit()
        audit_id = str(run.id)
    finally:
        db.close()

    for path in (
        f"/api/v1/exports/audits/{audit_id}/json",
        f"/api/v1/exports/audits/{audit_id}/markdown",
        f"/api/v1/exports/audits/{audit_id}/markdown?doc=action-plan",
        f"/api/v1/exports/audits/{audit_id}/html",
        f"/api/v1/exports/audits/{audit_id}/xlsx",
    ):
        assert api_client.get(path, headers=headers).status_code == 200
    pdf_res = api_client.get(f"/api/v1/exports/audits/{audit_id}/pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF-1.4")
    zip_res = api_client.get(f"/api/v1/exports/audits/{audit_id}/zip", headers=headers)
    assert zip_res.status_code == 200
    assert zip_res.headers["content-type"] == "application/zip"
