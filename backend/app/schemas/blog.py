"""Pydantic schemas for Blog Studio clusters, briefs, drafts, analyzer & humanizer."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ClusterCreateRequest(BaseModel):
    """Create a keyword cluster for a property."""

    property_id: uuid.UUID
    seed_keyword: str = Field(..., min_length=2, max_length=255)


class ClusterResponse(BaseModel):
    """Saved keyword cluster & hub-and-spoke plan."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    seed_keyword: str
    pillar_title: str
    cluster_map_json: dict[str, Any]
    created_at: datetime


class BriefGenerateRequest(BaseModel):
    """Generate an SEO/AEO content brief."""

    property_id: uuid.UUID
    target_keyword: str = Field(..., min_length=2, max_length=255)
    title: str | None = Field(default=None, max_length=255)
    author_name: str | None = Field(default=None, max_length=120)


class DraftCreateRequest(BaseModel):
    """Create or save a blog draft."""

    property_id: uuid.UUID
    cluster_id: uuid.UUID | None = None
    title: str = Field(..., min_length=1, max_length=255)
    target_keyword: str | None = Field(default=None, max_length=255)
    target_url: str | None = Field(default=None, max_length=1024)
    markdown_body: str = ""
    meta_description: str | None = None
    author_name: str | None = None


class DraftUpdateRequest(BaseModel):
    """Update draft content or status."""

    title: str | None = Field(default=None, max_length=255)
    target_keyword: str | None = Field(default=None, max_length=255)
    target_url: str | None = Field(default=None, max_length=1024)
    markdown_body: str | None = None
    status: str | None = Field(default=None, max_length=24)


class DraftResponse(BaseModel):
    """Blog draft with E-E-A-T, AEO, and pre-publish gate scores."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    cluster_id: uuid.UUID | None
    title: str
    target_keyword: str | None
    target_url: str | None
    markdown_body: str
    eeat_score: float | None
    aeo_readiness_score: float | None
    pre_publish_checks_json: dict[str, Any]
    status: str
    updated_at: datetime


class DraftAnalyzeRequest(BaseModel):
    """Analyze arbitrary Markdown/title/meta against E-E-A-T, AEO & Pre-Publish Gate."""

    title: str = Field(..., min_length=1, max_length=255)
    markdown_body: str
    meta_description: str | None = None
    author_name: str | None = None
    target_keyword: str | None = None
    target_url: str | None = None


class HumanizeRequest(BaseModel):
    """Clean invisible Unicode watermarks and conservative AI clichés."""

    text: str
    apply_cliche_swaps: bool = True
