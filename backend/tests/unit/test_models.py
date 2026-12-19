"""Unit tests for all 13 EchoSEO SQLAlchemy models and SQLite constraints."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import Base, build_engine
from app.models import (
    AuditFinding,
    AuditRun,
    ContentCluster,
    ContentDraft,
    CrawledPage,
    DriftBaseline,
    DriftComparison,
    FixKitItem,
    Ga4MetricDaily,
    GoogleConnection,
    GscMetricDaily,
    Property,
    User,
)


def _memory_session() -> Session:
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def test_all_13_tables_created_and_relational_flow_works() -> None:
    """All 13 ORM tables must create cleanly and support end-to-end relationships."""
    expected_tables = {
        "users",
        "google_connections",
        "properties",
        "audit_runs",
        "crawled_pages",
        "audit_findings",
        "fix_kit_items",
        "drift_baselines",
        "drift_comparisons",
        "gsc_metrics_daily",
        "ga4_metrics_daily",
        "content_clusters",
        "content_drafts",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))

    with _memory_session() as db:
        user = User(email="jayesh@example.com", full_name="Jayesh", password_hash="hash")
        db.add(user)
        db.flush()

        conn = GoogleConnection(
            user_id=user.id,
            google_email="jayesh@gmail.com",
            auth_mode="oauth2",
            encrypted_credentials="v1:mock:mock",
            scopes_granted=["https://www.googleapis.com/auth/webmasters.readonly"],
            credential_tier=1,
        )
        db.add(conn)
        db.flush()

        prop = Property(
            user_id=user.id,
            google_connection_id=conn.id,
            name="Main Blog",
            root_url="https://example.com",
            normalized_domain="example.com",
            asset_type="blog",
        )
        db.add(prop)
        db.flush()

        audit = AuditRun(property_id=prop.id, target_url="https://example.com", audit_scope="full")
        db.add(audit)
        db.flush()

        page = CrawledPage(
            audit_run_id=audit.id,
            url="https://example.com/",
            url_hash="abcd1234abcd1234",
            status_code=200,
            depth=0,
            word_count=650,
        )
        db.add(page)
        db.flush()

        finding = AuditFinding(
            audit_run_id=audit.id,
            crawled_page_id=page.id,
            pillar="WCAG",
            category="Contrast",
            rule_id="wcag-contrast-aa",
            severity="High",
            wcag_level="AA",
            title="Insufficient contrast on hero subtitle",
            evidence="ratio=3.1:1 (<4.5:1)",
            recommendation="Lighten text to #B0ABB8",
            effort="Low",
            surface="Codebase/CMS",
            verify_check="Re-run WCAG contrast check",
        )
        fix = FixKitItem(
            audit_run_id=audit.id,
            filename="01-org.jsonld",
            file_type="jsonld",
            target_location="Homepage <head>",
            content='{"@context":"https://schema.org"}',
        )
        baseline = DriftBaseline(
            property_id=prop.id,
            url="https://example.com/",
            url_hash="abcd1234abcd1234",
            html_sha256="a" * 64,
            schema_sha256="b" * 64,
        )
        db.add_all([finding, fix, baseline])
        db.flush()

        comp = DriftComparison(
            baseline_id=baseline.id,
            url_hash="abcd1234abcd1234",
            warning_count=1,
            diff_results_json=[{"rule": "title_changed"}],
        )
        gsc = GscMetricDaily(
            property_id=prop.id,
            metric_date=date(2026, 12, 19),
            page_url="https://example.com/",
            query_text="echo seo",
            clicks=12,
            impressions=200,
            ctr=0.06,
            position=5.2,
        )
        ga4 = Ga4MetricDaily(
            property_id=prop.id,
            metric_date=date(2026, 12, 19),
            landing_page="/",
            channel_group="AI Assistants",
            source_medium="chatgpt.com / ai-assistant",
            sessions=15,
            users=14,
            engagement_rate=0.72,
            bounce_rate=0.28,
            conversions=2,
        )
        cluster = ContentCluster(
            property_id=prop.id,
            seed_keyword="technical seo",
            pillar_title="Technical SEO Guide",
            cluster_map_json={"spokes": []},
        )
        db.add_all([comp, gsc, ga4, cluster])
        db.flush()

        draft = ContentDraft(
            property_id=prop.id,
            cluster_id=cluster.id,
            title="Core Web Vitals INP Guide",
            markdown_body="# INP Guide",
        )
        db.add(draft)
        db.commit()

        assert len(audit.findings) == 1
        assert len(audit.fix_kit_items) == 1
        assert len(baseline.comparisons) == 1
        assert len(cluster.drafts) == 1


def test_duplicate_property_url_per_user_rejected() -> None:
    """UniqueConstraint(user_id, root_url) must prevent duplicate properties."""
    with _memory_session() as db:
        user = User(email="u@example.com", full_name="U", password_hash="h")
        db.add(user)
        db.flush()
        db.add(
            Property(
                user_id=user.id,
                name="Site A",
                root_url="https://example.com",
                normalized_domain="example.com",
            )
        )
        db.commit()
        db.add(
            Property(
                user_id=user.id,
                name="Site A Dup",
                root_url="https://example.com",
                normalized_domain="example.com",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
