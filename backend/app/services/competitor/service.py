"""Service layer for Competitor Intelligence.

Handles CRUD for competitors, snapshot creation via manual crawl,
and keyword gap analysis. All operations are tenant-scoped by user_id.
"""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import (
    Competitor,
    CompetitorKeywordGap,
    CompetitorSnapshot,
)
from app.services.crawler.renderer import render_page, summarize_html_snapshot


class CompetitorError(Exception):
    """Raised when a competitor operation fails."""


def add_competitor(
    db: Session,
    user_id: UUID,
    name: str,
    domain: str,
) -> Competitor:
    """Add a new competitor for a user.

    Raises CompetitorError if the domain is already tracked by this user.
    """
    # Normalize domain (strip protocol, trailing slash, whitespace)
    domain = domain.strip().lower()
    for prefix in ("http://", "https://", "www."):
        if domain.startswith(prefix):
            domain = domain[len(prefix) :]
    domain = domain.rstrip("/")

    # Check for duplicate
    existing = db.scalar(
        select(Competitor).where(
            Competitor.user_id == user_id,
            Competitor.domain == domain,
        )
    )
    if existing is not None:
        raise CompetitorError(f"Competitor '{domain}' is already tracked.")

    competitor = Competitor(user_id=user_id, name=name, domain=domain)
    db.add(competitor)
    db.commit()
    db.refresh(competitor)
    return competitor


def list_competitors(db: Session, user_id: UUID) -> list[Competitor]:
    """List all competitors for a user, ordered by most recently created."""
    stmt = (
        select(Competitor)
        .where(Competitor.user_id == user_id)
        .options(selectinload(Competitor.snapshots))
        .order_by(Competitor.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_competitor(db: Session, competitor_id: UUID, user_id: UUID) -> Competitor:
    """Get a single competitor by ID, verifying ownership."""
    competitor = db.get(Competitor, competitor_id)
    if competitor is None:
        raise CompetitorError("Competitor not found.")
    if competitor.user_id != user_id:
        raise CompetitorError("Access denied.")
    return competitor


def delete_competitor(db: Session, competitor_id: UUID, user_id: UUID) -> None:
    """Delete a competitor, verifying ownership."""
    competitor = get_competitor(db, competitor_id, user_id)
    db.delete(competitor)
    db.commit()


def _extract_competitor_data(domain: str) -> dict[str, Any]:
    """Render a competitor homepage and extract basic SEO data.

    Uses Playwright renderer + HTML summarizer to get title, H1, word count,
    and schema detection. Returns a dict suitable for CompetitorSnapshot.
    """
    target_url = f"https://{domain}"
    if not target_url.startswith(("http://", "https://")):
        target_url = f"https://{target_url}"

    try:
        result = asyncio.run(render_page(target_url, mode="auto", capture_screenshots=False))
    except Exception:
        return {
            "seo_score": None,
            "wcag_score": None,
            "geo_score": None,
            "title": None,
            "h1": None,
            "word_count": 0,
            "has_schema": False,
        }

    if result.error or result.waf_suspected:
        return {
            "seo_score": None,
            "wcag_score": None,
            "geo_score": None,
            "title": None,
            "h1": None,
            "word_count": 0,
            "has_schema": False,
        }

    summary = summarize_html_snapshot(result.rendered_html)
    return {
        "seo_score": None,
        "wcag_score": None,
        "geo_score": None,
        "title": summary.title,
        "h1": summary.h1,
        "word_count": summary.word_count,
        "has_schema": len(summary.schema_types) > 0,
    }


def crawl_competitor(db: Session, competitor_id: UUID) -> CompetitorSnapshot:
    """Manually crawl a competitor's homepage and save a snapshot.

    Uses the Playwright renderer (manual crawl, homepage only) to extract
    basic page data. Scores (seo/wcag/geo) are not computed for competitors
    in this phase — they require the full 4-pillar engine.
    """
    competitor = db.get(Competitor, competitor_id)
    if competitor is None:
        raise CompetitorError("Competitor not found.")

    data = _extract_competitor_data(competitor.domain)

    snapshot = CompetitorSnapshot(
        competitor_id=competitor_id,
        seo_score=data["seo_score"],
        wcag_score=data["wcag_score"],
        geo_score=data["geo_score"],
        title=data["title"],
        h1=data["h1"],
        word_count=data["word_count"],
        has_schema=data["has_schema"],
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def get_snapshots(
    db: Session, competitor_id: UUID, limit: int = 10
) -> list[CompetitorSnapshot]:
    """Get historical snapshots for a competitor, most recent first."""
    stmt = (
        select(CompetitorSnapshot)
        .where(CompetitorSnapshot.competitor_id == competitor_id)
        .order_by(CompetitorSnapshot.captured_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def get_keyword_gaps(
    db: Session, competitor_id: UUID
) -> list[CompetitorKeywordGap]:
    """Get keyword gaps for a competitor.

    Positions default to null because GSC only returns *your* site's data,
    not competitor positions. This is an honest limitation — manual SERP
    checking is needed to fill these in.
    """
    stmt = (
        select(CompetitorKeywordGap)
        .where(CompetitorKeywordGap.competitor_id == competitor_id)
        .order_by(CompetitorKeywordGap.keyword.asc())
    )
    return list(db.scalars(stmt).all())


def upsert_keyword_gap(
    db: Session,
    competitor_id: UUID,
    keyword: str,
    competitor_position: int | None = None,
    our_position: int | None = None,
    status: str = "identified",
) -> CompetitorKeywordGap:
    """Create or update a keyword gap record."""
    existing = db.scalar(
        select(CompetitorKeywordGap).where(
            CompetitorKeywordGap.competitor_id == competitor_id,
            CompetitorKeywordGap.keyword == keyword,
        )
    )
    if existing is not None:
        existing.competitor_position = competitor_position
        existing.our_position = our_position
        existing.status = status
        db.commit()
        db.refresh(existing)
        return existing

    gap = CompetitorKeywordGap(
        competitor_id=competitor_id,
        keyword=keyword,
        competitor_position=competitor_position,
        our_position=our_position,
        status=status,
    )
    db.add(gap)
    db.commit()
    db.refresh(gap)
    return gap


__all__ = [
    "add_competitor",
    "list_competitors",
    "get_competitor",
    "delete_competitor",
    "crawl_competitor",
    "get_snapshots",
    "get_keyword_gaps",
    "upsert_keyword_gap",
    "CompetitorError",
]
