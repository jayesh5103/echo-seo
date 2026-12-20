"""Pydantic schemas for Drift Baselines and 17-Rule Drift Comparisons."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DriftBaselineCreateRequest(BaseModel):
    """Capture a baseline snapshot for a URL under a property."""

    property_id: uuid.UUID
    url: str | None = Field(default=None, max_length=1024)
    label: str | None = Field(default=None, max_length=120)
    raw_html: str | None = None
    cwv: dict[str, Any] | None = None


class DriftCompareRequest(BaseModel):
    """Compare live page (or provided HTML/metrics) against a DriftBaseline."""

    raw_html: str | None = None
    status_code: int | None = None
    cwv: dict[str, Any] | None = None
    wcag_summary: dict[str, Any] | None = None


class DriftBaselineResponse(BaseModel):
    """Stored baseline snapshot summary."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    property_id: uuid.UUID
    url: str
    url_hash: str
    label: str | None
    status_code: int | None
    title: str | None
    meta_description: str | None
    canonical_url: str | None
    robots_directive: str | None
    headings_json: dict[str, Any]
    structured_data_json: list[dict[str, Any]] = Field(
        validation_alias="schema_json",
        serialization_alias="schema_json",
    )
    cwv_json: dict[str, Any] | None
    wcag_summary_json: dict[str, Any] | None
    html_sha256: str
    schema_sha256: str
    captured_at: datetime


class DriftComparisonResponse(BaseModel):
    """Comparison diff result against a DriftBaseline."""

    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: uuid.UUID
    baseline_id: uuid.UUID
    url_hash: str
    critical_count: int
    warning_count: int
    info_count: int
    diff_results_json: list[dict[str, Any]]
    compared_at: datetime
