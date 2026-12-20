"""Pydantic schemas for Audit Runs, Crawled Pages, Findings, and Fix Kits."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AuditCreateRequest(BaseModel):
    """Payload to launch a new 4-pillar audit for a property."""

    property_id: uuid.UUID
    target_url: str | None = Field(default=None, max_length=512)
    audit_scope: Literal["quick", "full", "blog", "wcag_only"] = "full"
    max_pages: int = Field(default=20, ge=1, le=500)
    max_depth: int = Field(default=3, ge=1, le=5)
    render_mode: Literal["auto", "always", "never"] = "auto"
    capture_screenshots: bool = False


class AuditRunSummaryResponse(BaseModel):
    """Compact summary of an audit run for lists and launch responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    target_url: str
    audit_scope: str
    status: str
    progress_pct: int
    current_stage: str | None
    health_score: float | None
    seo_score: float | None
    aeo_score: float | None
    geo_score: float | None
    wcag_score: float | None
    pages_crawled: int
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class AuditRunDetailResponse(AuditRunSummaryResponse):
    """Full audit run detail including category weights and validated envelope."""

    category_scores_json: dict[str, Any]
    audit_envelope_json: dict[str, Any]


class CrawledPageResponse(BaseModel):
    """Per-URL crawled metrics and 4-pillar breakdown."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    audit_run_id: uuid.UUID
    url: str
    url_hash: str
    status_code: int | None
    depth: int
    title: str | None
    meta_description: str | None
    canonical_url: str | None
    h1_text: str | None
    word_count: int
    has_js_gap: bool
    seo_metrics_json: dict[str, Any]
    aeo_metrics_json: dict[str, Any]
    geo_metrics_json: dict[str, Any]
    wcag_metrics_json: dict[str, Any]
    desktop_screenshot_path: str | None
    mobile_screenshot_path: str | None


class AuditFindingResponse(BaseModel):
    """Actionable finding across SEO, AEO, GEO, or WCAG."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    audit_run_id: uuid.UUID
    crawled_page_id: uuid.UUID | None
    pillar: str
    category: str
    rule_id: str
    severity: str
    wcag_level: str | None
    title: str
    evidence: str
    recommendation: str
    effort: str
    surface: str
    verify_check: str
    is_resolved: bool


class AuditFindingResolveRequest(BaseModel):
    """Toggle resolution status of an audit finding."""

    is_resolved: bool


class FixKitItemResponse(BaseModel):
    """Ready-to-paste remediation artifact."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    audit_run_id: uuid.UUID
    filename: str
    file_type: str
    target_location: str
    content: str
    ready_to_paste: bool
    unconfirmed_facts_json: list[str]
