"""SQLAlchemy ORM models for all 13 EchoSEO entities."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _new_uuid() -> uuid.UUID:
    return uuid.uuid4()


class User(Base):
    """Platform user account."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="owner")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    google_connections: Mapped[list[GoogleConnection]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    properties: Mapped[list[Property]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    competitors: Mapped[list[Competitor]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    content_gaps: Mapped[list[ContentGap]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    local_businesses: Mapped[list[LocalBusiness]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    alerts: Mapped[list[Alert]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    schedules: Mapped[list[Schedule]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    integrations: Mapped[list[Integration]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    audits: Mapped[list[AuditRun]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    client_portals: Mapped[list[ClientPortal]] = relationship(
        back_populates="agency_user", cascade="all, delete-orphan"
    )


class GoogleConnection(Base):
    """Encrypted credential vault for Google OAuth2, Service Accounts, and API keys."""

    __tablename__ = "google_connections"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    auth_mode: Mapped[str] = mapped_column(String(30), nullable=False)
    encrypted_credentials: Mapped[str] = mapped_column(Text, nullable=False)
    scopes_granted: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    credential_tier: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    user: Mapped[User] = relationship(back_populates="google_connections")
    properties: Mapped[list[Property]] = relationship(back_populates="google_connection")


class Property(Base):
    """Tracked website, blog, e-commerce store, or local business property."""

    __tablename__ = "properties"
    __table_args__ = (UniqueConstraint("user_id", "root_url", name="uq_properties_user_root_url"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_connections.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    root_url: Mapped[str] = mapped_column(String(512), nullable=False)
    normalized_domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    asset_type: Mapped[str] = mapped_column(String(30), nullable=False, default="website")
    detected_industry: Mapped[str | None] = mapped_column(String(50), nullable=True)
    gsc_property_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    ga4_property_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_audited_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    user: Mapped[User] = relationship(back_populates="properties")
    google_connection: Mapped[GoogleConnection | None] = relationship(
        back_populates="properties"
    )
    audit_runs: Mapped[list[AuditRun]] = relationship(
        back_populates="property", cascade="all, delete-orphan"
    )
    drift_baselines: Mapped[list[DriftBaseline]] = relationship(
        back_populates="property", cascade="all, delete-orphan"
    )
    local_business: Mapped[LocalBusiness | None] = relationship(
        back_populates="property", cascade="all, delete-orphan", uselist=False
    )
    products: Mapped[list[Product]] = relationship(
        back_populates="property", cascade="all, delete-orphan"
    )
    schedules: Mapped[list[Schedule]] = relationship(
        back_populates="property", cascade="all, delete-orphan"
    )


class AuditRun(Base):
    """Execution record for a 4-pillar SEO/AEO/GEO/WCAG audit."""

    __tablename__ = "audit_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    property_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    target_url: Mapped[str] = mapped_column(String(512), nullable=False)
    audit_scope: Mapped[str] = mapped_column(String(30), nullable=False, default="full")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="queued", index=True)
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_stage: Mapped[str | None] = mapped_column(String(80), nullable=True)
    health_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    seo_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    aeo_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    geo_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    wcag_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    pages_crawled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    category_scores_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    audit_envelope_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    property: Mapped[Property | None] = relationship(back_populates="audit_runs")
    user: Mapped[User | None] = relationship(back_populates="audits")
    crawled_pages: Mapped[list[CrawledPage]] = relationship(
        back_populates="audit_run", cascade="all, delete-orphan"
    )
    findings: Mapped[list[AuditFinding]] = relationship(
        back_populates="audit_run", cascade="all, delete-orphan"
    )
    fix_kit_items: Mapped[list[FixKitItem]] = relationship(
        back_populates="audit_run", cascade="all, delete-orphan"
    )


class CrawledPage(Base):
    """Per-URL parsed metadata and 4-pillar signals captured during an AuditRun."""

    __tablename__ = "crawled_pages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    audit_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("audit_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    url_hash: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    meta_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    canonical_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    h1_text: Mapped[str | None] = mapped_column(String(512), nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_js_gap: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    seo_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    aeo_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    geo_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    wcag_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    desktop_screenshot_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mobile_screenshot_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    audit_run: Mapped[AuditRun] = relationship(back_populates="crawled_pages")
    findings: Mapped[list[AuditFinding]] = relationship(back_populates="crawled_page")


class AuditFinding(Base):
    """Evidence-backed issue or info observation across SEO, AEO, GEO, or WCAG."""

    __tablename__ = "audit_findings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    audit_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("audit_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crawled_page_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("crawled_pages.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    pillar: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    wcag_level: Mapped[str | None] = mapped_column(String(8), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    effort: Mapped[str] = mapped_column(String(16), nullable=False)
    surface: Mapped[str] = mapped_column(String(32), nullable=False)
    verify_check: Mapped[str] = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    audit_run: Mapped[AuditRun] = relationship(back_populates="findings")
    crawled_page: Mapped[CrawledPage | None] = relationship(back_populates="findings")


class FixKitItem(Base):
    """Ready-to-paste code or config fix artifact generated from verified audit data."""

    __tablename__ = "fix_kit_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    audit_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("audit_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filename: Mapped[str] = mapped_column(String(120), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)
    target_location: Mapped[str] = mapped_column(String(120), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    ready_to_paste: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    unconfirmed_facts_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    audit_run: Mapped[AuditRun] = relationship(back_populates="fix_kit_items")


class DriftBaseline(Base):
    """Known-good snapshot of SEO, CWV, and WCAG attributes for drift monitoring."""

    __tablename__ = "drift_baselines"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    url_hash: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    meta_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    canonical_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    robots_directive: Mapped[str | None] = mapped_column(String(255), nullable=True)
    headings_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    schema_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    cwv_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    wcag_summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    html_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    property: Mapped[Property] = relationship(back_populates="drift_baselines")
    comparisons: Mapped[list[DriftComparison]] = relationship(
        back_populates="baseline", cascade="all, delete-orphan"
    )


class DriftComparison(Base):
    """Diff result comparing current live state against a DriftBaseline."""

    __tablename__ = "drift_comparisons"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    baseline_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("drift_baselines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url_hash: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    critical_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    info_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    diff_results_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    compared_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    baseline: Mapped[DriftBaseline] = relationship(back_populates="comparisons")


class GscMetricDaily(Base):
    """Cached Google Search Console daily performance telemetry."""

    __tablename__ = "gsc_metrics_daily"
    __table_args__ = (
        UniqueConstraint(
            "property_id",
            "metric_date",
            "page_url",
            "query_text",
            "device",
            "country",
            name="uq_gsc_metric_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    page_url: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    query_text: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    device: Mapped[str] = mapped_column(String(16), nullable=False, default="ALL")
    country: Mapped[str] = mapped_column(String(8), nullable=False, default="ALL")
    clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    impressions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ctr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    position: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class Ga4MetricDaily(Base):
    """Cached Google Analytics 4 daily organic & AI-assistant channel telemetry."""

    __tablename__ = "ga4_metrics_daily"
    __table_args__ = (
        UniqueConstraint(
            "property_id",
            "metric_date",
            "landing_page",
            "channel_group",
            "source_medium",
            name="uq_ga4_metric_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    landing_page: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    channel_group: Mapped[str] = mapped_column(String(64), nullable=False)
    source_medium: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    sessions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    users: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    engagement_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    bounce_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    conversions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ContentCluster(Base):
    """Semantic topic cluster and hub-and-spoke plan."""

    __tablename__ = "content_clusters"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seed_keyword: Mapped[str] = mapped_column(String(255), nullable=False)
    pillar_title: Mapped[str] = mapped_column(String(255), nullable=False)
    cluster_map_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    drafts: Mapped[list[ContentDraft]] = relationship(back_populates="cluster")


class ContentDraft(Base):
    """Blog article or landing page draft managed in the Content Studio."""

    __tablename__ = "content_drafts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cluster_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("content_clusters.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    target_keyword: Mapped[str | None] = mapped_column(String(255), nullable=True)
    target_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    markdown_body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    eeat_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    aeo_readiness_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    pre_publish_checks_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    cluster: Mapped[ContentCluster | None] = relationship(back_populates="drafts")
    content_gaps: Mapped[list[ContentGap]] = relationship(back_populates="content_draft")


class Competitor(Base):
    """Competitor domain tracked for intelligence comparison."""

    __tablename__ = "competitors"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (
        UniqueConstraint("user_id", "domain", name="uq_competitors_user_domain"),
    )

    user: Mapped[User] = relationship(back_populates="competitors")
    snapshots: Mapped[list[CompetitorSnapshot]] = relationship(
        back_populates="competitor", cascade="all, delete-orphan"
    )
    keyword_gaps: Mapped[list[CompetitorKeywordGap]] = relationship(
        back_populates="competitor", cascade="all, delete-orphan"
    )
    content_gaps: Mapped[list[ContentGap]] = relationship(
        back_populates="competitor", cascade="all, delete-orphan"
    )


class CompetitorSnapshot(Base):
    """Periodic crawl snapshot of a competitor."""

    __tablename__ = "competitor_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    competitor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("competitors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seo_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    wcag_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    geo_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    h1: Mapped[str | None] = mapped_column(String(512), nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_schema: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    competitor: Mapped[Competitor] = relationship(back_populates="snapshots")


class CompetitorKeywordGap(Base):
    """Keyword gap between user and competitor."""

    __tablename__ = "competitor_keyword_gaps"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    competitor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("competitors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    keyword: Mapped[str] = mapped_column(String(255), nullable=False)
    competitor_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    our_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="identified")

    competitor: Mapped[Competitor] = relationship(back_populates="keyword_gaps")


class ContentGap(Base):
    """Keyword/content opportunity where a competitor ranks but the user does not."""

    __tablename__ = "content_gaps"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    competitor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("competitors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    keyword: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    competitor_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    our_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    search_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    keyword_difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="identified"
    )
    content_draft_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("content_drafts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    __table_args__ = (
        UniqueConstraint("user_id", "keyword", name="uq_content_gaps_user_keyword"),
    )

    user: Mapped[User] = relationship(back_populates="content_gaps")
    competitor: Mapped[Competitor | None] = relationship(back_populates="content_gaps")
    content_draft: Mapped[ContentDraft | None] = relationship(
        back_populates="content_gaps"
    )


class LocalBusiness(Base):
    """Local business profile tracked for Local SEO (NAP, GBP, citations)."""

    __tablename__ = "local_businesses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    business_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    address: Mapped[str | None] = mapped_column(String(512), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    website: Mapped[str | None] = mapped_column(String(512), nullable=True)
    google_business_profile_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    __table_args__ = (
        UniqueConstraint("user_id", "business_name", name="uq_local_businesses_user_name"),
    )

    user: Mapped[User] = relationship(back_populates="local_businesses")
    property: Mapped[Property | None] = relationship(back_populates="local_business")
    citations: Mapped[list[LocalCitation]] = relationship(
        back_populates="local_business", cascade="all, delete-orphan"
    )
    rankings: Mapped[list[LocalRanking]] = relationship(
        back_populates="local_business", cascade="all, delete-orphan"
    )


class LocalCitation(Base):
    """Directory citation for a local business with NAP consistency tracking."""

    __tablename__ = "local_citations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    local_business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("local_businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    directory: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    business_name_on_listing: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_on_listing: Mapped[str | None] = mapped_column(String(512), nullable=True)
    phone_on_listing: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # status: consistent / inconsistent / missing
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="consistent"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    local_business: Mapped[LocalBusiness] = relationship(back_populates="citations")

    __table_args__ = (
        UniqueConstraint(
            "local_business_id",
            "directory",
            name="uq_local_citations_business_directory",
        ),
    )


class LocalRanking(Base):
    """Local pack ranking snapshot for a local business keyword."""

    __tablename__ = "local_rankings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    local_business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("local_businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    keyword: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    map_pack_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    organic_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    local_business: Mapped[LocalBusiness] = relationship(back_populates="rankings")


class Product(Base):
    """E-commerce product tracked for schema, price, and stock monitoring."""

    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    price: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stock_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    schema_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_checked: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    property: Mapped[Property] = relationship(back_populates="products")
    changes: Mapped[list[ProductChange]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class ProductChange(Base):
    """Detected change on a product page (price, stock, title, schema)."""

    __tablename__ = "product_changes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field: Mapped[str] = mapped_column(String(64), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    product: Mapped[Product] = relationship(back_populates="changes")


class Alert(Base):
    """In-app alert for users (critical issues, new findings, drift, etc.)."""

    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alert_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # critical_issue, new_finding, drift, traffic_drop
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, default="info"
    )  # critical, high, medium, low, info
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="alerts")


class Schedule(Base):
    """Scheduled audit for a property (weekly/monthly)."""

    __tablename__ = "schedules"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    frequency: Mapped[str] = mapped_column(
        String(20), nullable=False, default="weekly"
    )  # weekly, monthly
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_run: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    user: Mapped[User] = relationship(back_populates="schedules")
    property: Mapped[Property] = relationship(back_populates="schedules")


class Integration(Base):
    """Third-party integration for a user (WordPress, Shopify, etc.)."""

    __tablename__ = "integrations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    integration_type: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # wordpress, shopify, etc.
    config_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    __table_args__ = (
        UniqueConstraint("user_id", "integration_type", name="uq_integrations_user_type"),
    )

    __table_args__ = (
        UniqueConstraint("user_id", "integration_type", name="uq_integrations_user_type"),
    )

    user: Mapped[User] = relationship(back_populates="integrations")


class ClientPortal(Base):
    """White-label client portal for agencies to share branded dashboards."""

    __tablename__ = "client_portals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    agency_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subdomain: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    brand_name: Mapped[str] = mapped_column(String(120), nullable=False)
    brand_color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    properties_visible: Mapped[list[uuid.UUID]] = mapped_column(
        JSON, nullable=False, default=list
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    agency_user: Mapped[User] = relationship(
        foreign_keys=[agency_user_id], back_populates="client_portals"
    )
    properties: Mapped[list["ClientPortalProperty"]] = relationship(
        "ClientPortalProperty",
        back_populates="portal",
        cascade="all, delete-orphan",
    )


class ClientPortalProperty(Base):
    """Link between a client portal and a property (which properties are visible)."""

    __tablename__ = "client_portal_properties"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_new_uuid)
    portal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("client_portals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    portal: Mapped[ClientPortal] = relationship(back_populates="properties")
    property: Mapped[Property] = relationship()


ClientPortal.properties = relationship(
    "ClientPortalProperty",
    back_populates="portal",
    cascade="all, delete-orphan",
)
