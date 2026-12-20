"""Pydantic schemas for Google credential vault, GSC, GA4, and PSI/CrUX APIs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GoogleConnectionResponse(BaseModel):
    """Sanitized Google connection record (never exposes encrypted blob or secrets)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    google_email: str | None
    auth_mode: str
    scopes_granted: list[str]
    credential_tier: int
    status: str
    created_at: datetime
    updated_at: datetime


class OAuthStartResponse(BaseModel):
    """Authorization URL and CSRF state returned when starting OAuth2 PKCE."""

    authorization_url: str
    state: str


class ServiceAccountCreateRequest(BaseModel):
    """Payload to store an encrypted Google Service Account JSON."""

    service_account_json: str = Field(..., min_length=20)
    scopes: list[str] = Field(
        default_factory=lambda: [
            "https://www.googleapis.com/auth/webmasters.readonly",
            "https://www.googleapis.com/auth/analytics.readonly",
        ]
    )


class ApiKeyCreateRequest(BaseModel):
    """Payload to store an encrypted Google API key (Tier 0 PSI/CrUX)."""

    api_key: str = Field(..., min_length=10, max_length=256)
    label: str | None = Field(default="PSI / CrUX API Key", max_length=120)


class GscSyncRequest(BaseModel):
    """Sync GSC analytics into local DB cache."""

    property_id: uuid.UUID
    days: int = Field(default=28, ge=1, le=480)
    force_refresh: bool = False


class GscInspectRequest(BaseModel):
    """Request live URL Inspection via GSC."""

    property_id: uuid.UUID
    inspection_url: str = Field(..., max_length=1024)


class GscMetricRowResponse(BaseModel):
    """Cached GSC daily metric row."""

    model_config = ConfigDict(from_attributes=True)

    metric_date: date
    page_url: str
    query_text: str
    device: str
    country: str
    clicks: int
    impressions: int
    ctr: float
    position: float


class GscAnalyticsSummaryResponse(BaseModel):
    """Cached GSC analytics payload with caveat metadata."""

    property_id: uuid.UUID
    gsc_property_uri: str | None
    rows_count: int
    totals: dict[str, float]
    caveat: dict[str, Any]
    quick_wins: list[dict[str, Any]]
    rows: list[GscMetricRowResponse]


class Ga4SyncRequest(BaseModel):
    """Sync GA4 telemetry into local DB cache."""

    property_id: uuid.UUID
    days: int = Field(default=28, ge=1, le=480)
    force_refresh: bool = False


class Ga4MetricRowResponse(BaseModel):
    """Cached GA4 daily metric row."""

    model_config = ConfigDict(from_attributes=True)

    metric_date: date
    landing_page: str
    channel_group: str
    source_medium: str
    sessions: int
    users: int
    engagement_rate: float
    bounce_rate: float
    conversions: int


class Ga4AnalyticsSummaryResponse(BaseModel):
    """Cached GA4 Organic + AI Assistants summary with honesty caveat."""

    property_id: uuid.UUID
    ga4_property_id: str | None
    rows_count: int
    channel_totals: dict[str, dict[str, int]]
    caveat: str
    rows: list[Ga4MetricRowResponse]
