"""Pydantic schemas and URL normalization helpers for Property CRUD."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal
from urllib.parse import urlparse, urlunparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

AssetType = Literal["website", "blog", "ecommerce", "local", "agency"]


def normalize_property_root_url(raw_url: str) -> tuple[str, str]:
    """Normalize a property root URL into `(canonical_root_url, normalized_domain)`.

    Rejects missing schemes/hosts, non-http(s) schemes, whitespace/control chars,
    and userinfo components. Preserves non-default ports and non-root path prefixes
    (e.g., `https://example.com/blog`).
    """
    cleaned = raw_url.strip()
    if not cleaned or any(ord(ch) <= 0x20 or ord(ch) == 0x7F for ch in cleaned):
        raise ValueError("Property URL contains invalid whitespace or control characters")

    parsed = urlparse(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise ValueError("Property URL must start with http:// or https://")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError("Property URL must not contain userinfo credentials")

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname:
        raise ValueError("Property URL must include a valid hostname")

    port = parsed.port
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None

    netloc = f"[{hostname}]" if ":" in hostname else hostname
    if port:
        netloc = f"{netloc}:{port}"

    path = parsed.path.rstrip("/")
    canonical = urlunparse((scheme, netloc, path, "", "", ""))
    return canonical, hostname


class PropertyCreateRequest(BaseModel):
    """Payload to register a new website, blog, or store property."""

    name: str = Field(min_length=1, max_length=160)
    root_url: str = Field(min_length=4, max_length=512)
    asset_type: AssetType = "website"
    gsc_property_uri: str | None = Field(default=None, max_length=512)
    ga4_property_id: str | None = Field(default=None, max_length=64)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Property name cannot be blank")
        return stripped


class PropertyUpdateRequest(BaseModel):
    """Payload to update property metadata or Google property bindings."""

    name: str | None = Field(default=None, min_length=1, max_length=160)
    asset_type: AssetType | None = None
    gsc_property_uri: str | None = Field(default=None, max_length=512)
    ga4_property_id: str | None = Field(default=None, max_length=64)


class PropertyResponse(BaseModel):
    """Public property representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    root_url: str
    normalized_domain: str
    asset_type: str
    detected_industry: str | None
    gsc_property_uri: str | None
    ga4_property_id: str | None
    last_audited_at: datetime | None
    created_at: datetime
