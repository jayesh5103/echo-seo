"""Unit tests for scorer.py, json_validator.py, and fix_kit_generator.py (Module 2.5)."""

from __future__ import annotations

import pytest

from app.services.engines.fix_kit_generator import generate_fix_kit
from app.services.engines.scorer import compute_weighted_health_score, synthesize_audit_scores
from app.services.engines.types import EngineFinding, EngineResult
from app.services.exports.json_validator import (
    AuditEnvelopeValidationError,
    validate_audit_envelope,
)


def test_weighted_health_score_renormalizes_missing_cwv() -> None:
    # Only technical_seo (0.20) and wcag_accessibility (0.15) measured -> weights 0.5714 / 0.4286
    score, weights = compute_weighted_health_score(
        {
            "technical_seo": 80.0,
            "content_eeat": None,
            "onpage_images": None,
            "schema_data": None,
            "performance_cwv": None,
            "aeo_geo": None,
            "wcag_accessibility": 100.0,
        }
    )
    assert score is not None
    assert abs(sum(weights.values()) - 1.0) < 0.001
    expected = round((80.0 * 0.20 + 100.0 * 0.15) / 0.35, 1)
    assert score == expected
    assert compute_weighted_health_score({}) == (None, {})


def test_synthesize_audit_scores_and_fix_kit_to_confirm() -> None:
    findings = [
        EngineFinding(
            pillar="SEO",
            category="Schema",
            rule_id="schema-none-detected",
            severity="High",
            title="No structured data",
            evidence="0 blocks",
            recommendation="Add Organization JSON-LD",
            effort="Low",
            surface="Codebase/CMS",
            verify_check="Inspect <head>",
            page_url="https://example.com/",
        ),
        EngineFinding(
            pillar="GEO",
            category="Discovery",
            rule_id="geo-llms-txt-absent",
            severity="Info",
            title="/llms.txt absent",
            evidence="404",
            recommendation="Optional llms.txt",
            effort="Low",
            surface="Hosting/DNS",
            verify_check="Check /llms.txt",
        ),
        EngineFinding(
            pillar="WCAG",
            category="Operable",
            rule_id="wcag-2.4.1-missing-skip-link",
            severity="Low",
            title="No skip link",
            evidence="No #main link",
            recommendation="Add skip link",
            effort="Low",
            surface="Codebase/CMS",
            verify_check="Press Tab",
        ),
    ]
    seo_page = EngineResult(
        pillar="SEO",
        score=82.0,
        subscores={"technical": 90.0, "onpage": 85.0, "images": 95.0, "schema": 60.0},
    )
    seo_site = EngineResult(
        pillar="SEO", score=84.0, subscores={"site_technical": 88.0, "cwv": None}
    )
    aeo_page = EngineResult(pillar="AEO", score=78.0)
    geo_page = EngineResult(pillar="GEO", score=80.0, subscores={"citability": 85.0})
    agentic = EngineResult(pillar="GEO", score=90.0)
    wcag_page = EngineResult(pillar="WCAG", score=92.0)

    report = synthesize_audit_scores(
        seo_site=seo_site,
        seo_pages=[seo_page],
        aeo_pages=[aeo_page],
        geo_pages=[geo_page],
        agentic_res=agentic,
        wcag_pages=[wcag_page],
        all_findings=findings,
    )
    assert report.health_score is not None and report.health_score > 80.0
    assert report.category_scores["performance_cwv"] is None
    assert "performance_cwv" not in report.effective_weights
    # Info findings are excluded from top_priorities
    assert all(p["severity"] != "Info" for p in report.top_priorities)
    assert report.top_priorities[0]["rule_id"] == "schema-none-detected"

    fix_items = generate_fix_kit(
        target_url="https://example.com/",
        findings=findings,
        pages_meta=[
            {
                "url": "https://example.com/",
                "title": None,
                "meta_description": None,
                "canonical_url": None,
                "open_graph": {},
            }
        ],
    )
    by_name = {i.filename: i for i in fix_items}
    assert "01-organization-website.jsonld" in by_name
    assert by_name["01-organization-website.jsonld"].ready_to_paste is False
    assert len(by_name["01-organization-website.jsonld"].unconfirmed_facts) >= 1
    assert "03-llms-draft.txt" in by_name
    assert "04-meta-canonical-fixes.csv" in by_name
    assert "05-wcag-remediation.html" in by_name


def test_json_validator_enforces_honesty_gates() -> None:
    base_envelope = {
        "schema_version": "1.0.0",
        "audit_id": "a1",
        "property_id": "p1",
        "target_url": "https://example.com/",
        "status": "completed",
        "scores": {"health": 88.0, "seo": 90.0, "aeo": 85.0, "geo": 84.0, "wcag": 92.0},
        "category_scores": {"technical_seo": 90.0},
        "effective_weights": {"technical_seo": 1.0},
        "pages": [],
        "findings": [],
        "top_priorities": [],
        "agentic": {"lighthouse_agentic_browsing": "5/7"},
        "search_telemetry_metrics": {
            "gsc_connected": False,
            "search_volume": None,
            "keyword_difficulty": None,
            "serp_position": None,
        },
        "honesty_checks": [],
    }
    checks = validate_audit_envelope(base_envelope)
    assert "cwv_lcp_inp_cls_only" in checks

    # 1. FID mention rejected
    bad_fid = {**base_envelope, "findings": [{"rule_id": "cwv", "title": "Bad FID score"}]}
    with pytest.raises(AuditEnvelopeValidationError, match="FID"):
        validate_audit_envelope(bad_fid)

    # 2. FAQPage severity != Info rejected
    bad_faq = {
        **base_envelope,
        "findings": [{"rule_id": "schema-retired-rich-result-faqpage", "severity": "Medium"}],
    }
    with pytest.raises(AuditEnvelopeValidationError, match="FAQPage"):
        validate_audit_envelope(bad_faq)

    # 3. AGENTIC_BROWSING as percentage rejected
    bad_pct = {**base_envelope, "agentic": {"lighthouse_agentic_browsing": "71%"}}
    with pytest.raises(AuditEnvelopeValidationError, match="X/N"):
        validate_audit_envelope(bad_pct)

    # 4. Fabricated search volume when GSC disconnected rejected
    bad_vol = {
        **base_envelope,
        "search_telemetry_metrics": {"gsc_connected": False, "search_volume": 1200},
    }
    with pytest.raises(AuditEnvelopeValidationError, match="search_volume"):
        validate_audit_envelope(bad_vol)
