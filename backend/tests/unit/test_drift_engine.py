"""Unit & API integration tests for Drift Baseline & 17-Rule Diff Engine (Module 3.5)."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, build_engine, reset_engine
from app.main import create_app
from app.services.drift.baseline_service import extract_snapshot_from_html
from app.services.drift.diff_engine import DRIFT_RULE_IDS, compute_drift_diff


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_drift.db"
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


def test_17_drift_diff_rules_coverage() -> None:
    assert len(DRIFT_RULE_IDS) == 17

    base_html = """<!DOCTYPE html>
    <html lang="en">
    <head>
      <title>Baseline Title</title>
      <meta name="description" content="Baseline meta description text." />
      <link rel="canonical" href="https://example.com/" />
      <script type="application/ld+json">{"@type": "Organization", "name": "Echo"}</script>
    </head>
    <body><main><h1>Main Heading</h1><h2>Question?</h2></main></body>
    </html>"""

    base_snap = extract_snapshot_from_html(
        url="https://example.com/",
        html=base_html,
        status_code=200,
        cwv={"lcp_ms": 1800.0, "inp_ms": 100.0, "cls": 0.03},
        wcag_summary={"aa_failures": 0, "contrast_failures": 0, "target_failures": 0},
    )

    # Identical snapshot -> 0 diffs
    clean = compute_drift_diff(base_snap, base_snap)
    assert clean["critical_count"] == 0
    assert clean["warning_count"] == 0
    assert clean["info_count"] == 0

    # Mutated snapshot triggering Critical + Warning + Info rules
    bad_html = """<!DOCTYPE html>
    <html lang="en">
    <head>
      <title>Changed Title</title>
      <meta name="robots" content="noindex" />
      <meta name="description" content="Changed description text." />
      <link rel="canonical" href="https://evil.example.com/" />
    </head>
    <body><main><h1>Changed H1</h1><h2>Changed H2</h2></main></body>
    </html>"""

    regressed_snap = extract_snapshot_from_html(
        url="https://example.com/",
        html=bad_html,
        status_code=404,
        cwv={"lcp_ms": 2600.0, "inp_ms": 190.0, "cls": 0.12},
        wcag_summary={"aa_failures": 3, "contrast_failures": 2, "target_failures": 1},
    )
    diff = compute_drift_diff(base_snap, regressed_snap)
    rules = {d["rule_id"] for d in diff["diffs"]}

    assert "drift-status-4xx" in rules
    assert "drift-accidental-noindex" in rules
    assert "drift-canonical-hijack" in rules
    assert "drift-schema-deleted" in rules
    assert "drift-wcag-contrast-regression" in rules
    assert "drift-wcag-target-regression" in rules
    assert "drift-title-changed" in rules
    assert "drift-meta-description-changed" in rules
    assert "drift-h1-changed" in rules
    assert "drift-h2-h3-structure-changed" in rules
    assert "drift-cwv-lcp-regression" in rules
    assert "drift-cwv-inp-regression" in rules
    assert "drift-cwv-cls-regression" in rules
    assert "drift-html-digest-changed" in rules
    assert diff["critical_count"] == 5

    # Also test 5xx, 301 Info redirect, and schema-mutated rules
    mutated_schema_html = base_html.replace('"Echo"', '"Echo v2"')
    mutated_snap = extract_snapshot_from_html(
        url="https://example.com/",
        html=mutated_schema_html,
        status_code=301,
    )
    diff2 = compute_drift_diff(base_snap, mutated_snap)
    rules2 = {d["rule_id"] for d in diff2["diffs"]}
    assert "drift-status-redirect-changed" in rules2
    assert "drift-schema-mutated" in rules2

    down_snap = {**base_snap, "status_code": 503}
    diff5xx = compute_drift_diff(base_snap, down_snap)
    assert any(d["rule_id"] == "drift-status-5xx" for d in diff5xx["diffs"])


def test_drift_api_endpoints_and_isolation(api_client: TestClient) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={"email": "drift@example.com", "full_name": "Drift", "password": "StrongPassword!1"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    prop_res = api_client.post(
        "/api/v1/properties",
        headers=headers,
        json={"name": "Drift Site", "root_url": "https://93.184.216.34"},
    )
    prop_id = prop_res.json()["id"]

    base_html = """<!DOCTYPE html><html lang="en"><head>
      <title>Stable Release</title>
      <link rel="canonical" href="https://93.184.216.34/" />
    </head><body><main><h1>Home</h1></main></body></html>"""

    create_res = api_client.post(
        "/api/v1/drift/baselines",
        headers=headers,
        json={
            "property_id": prop_id,
            "label": "v1.0",
            "raw_html": base_html,
            "cwv": {"lcp_ms": 1500.0, "inp_ms": 90.0, "cls": 0.02},
        },
    )
    assert create_res.status_code == 201
    baseline_id = create_res.json()["id"]

    list_res = api_client.get(f"/api/v1/drift/baselines?property_id={prop_id}", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # Compare against regressed HTML with accidental noindex
    regressed_html = base_html.replace(
        "<head>", "<head><meta name='robots' content='noindex' />"
    )
    cmp_res = api_client.post(
        f"/api/v1/drift/baselines/{baseline_id}/compare",
        headers=headers,
        json={"raw_html": regressed_html, "status_code": 200},
    )
    assert cmp_res.status_code == 200
    assert cmp_res.json()["critical_count"] >= 1

    hist_res = api_client.get(
        f"/api/v1/drift/baselines/{baseline_id}/comparisons", headers=headers
    )
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 1

    # Cross-tenant isolation check
    reg2 = api_client.post(
        "/api/v1/auth/register",
        json={"email": "other2@example.com", "full_name": "Other", "password": "StrongPassword!1"},
    )
    headers2 = {"Authorization": f"Bearer {reg2.json()['access_token']}"}
    assert (
        api_client.get(
            f"/api/v1/drift/baselines/{baseline_id}/comparisons", headers=headers2
        ).status_code
        == 404
    )

    del_res = api_client.delete(f"/api/v1/drift/baselines/{baseline_id}", headers=headers)
    assert del_res.status_code == 204
    # Confirm httpx import used in signature/future live tests cleanly
    assert httpx.__name__ == "httpx"
