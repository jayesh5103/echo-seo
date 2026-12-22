"""Service layer for Content Gap Analysis.

Identifies keyword opportunities where competitors rank but the user does not,
and bridges to Blog Studio brief generation for content creation.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import (
    Competitor,
    CompetitorKeywordGap,
    ContentDraft,
    ContentGap,
)
from app.services.blog.clusterer import generate_content_brief


class ContentGapError(Exception):
    """Raised when a content gap operation fails."""


def list_content_gaps(
    db: Session,
    user_id: UUID,
    status: str | None = None,
) -> list[ContentGap]:
    """List all content gaps for a user, optionally filtered by status."""
    stmt = (
        select(ContentGap)
        .where(ContentGap.user_id == user_id)
        .options(selectinload(ContentGap.competitor))
        .options(selectinload(ContentGap.content_draft))
        .order_by(ContentGap.created_at.desc())
    )
    if status is not None:
        stmt = stmt.where(ContentGap.status == status)
    return list(db.scalars(stmt).all())


def add_content_gap(
    db: Session,
    user_id: UUID,
    keyword: str,
    competitor_id: UUID | None = None,
    competitor_position: int | None = None,
    our_position: int | None = None,
    search_volume: int | None = None,
    keyword_difficulty: int | None = None,
    status: str = "identified",
) -> ContentGap:
    """Add a new content gap opportunity.

    Honesty rule: search_volume and keyword_difficulty remain null unless
    sourced from a paid API — they are never fabricated.
    """
    # Verify competitor ownership if provided
    if competitor_id is not None:
        comp = db.get(Competitor, competitor_id)
        if comp is None or comp.user_id != user_id:
            raise ContentGapError("Competitor not found or access denied.")

    # Check for duplicate keyword
    existing = db.scalar(
        select(ContentGap).where(
            ContentGap.user_id == user_id,
            ContentGap.keyword == keyword.strip().lower(),
        )
    )
    if existing is not None:
        raise ContentGapError(f"Keyword gap '{keyword}' is already tracked.")

    gap = ContentGap(
        user_id=user_id,
        competitor_id=competitor_id,
        keyword=keyword.strip().lower(),
        competitor_position=competitor_position,
        our_position=our_position,
        search_volume=search_volume,
        keyword_difficulty=keyword_difficulty,
        status=status,
    )
    db.add(gap)
    db.commit()
    db.refresh(gap)
    return gap


def get_content_gap(db: Session, gap_id: UUID, user_id: UUID) -> ContentGap:
    """Get a single content gap by ID, verifying ownership."""
    gap = db.get(ContentGap, gap_id)
    if gap is None:
        raise ContentGapError("Content gap not found.")
    if gap.user_id != user_id:
        raise ContentGapError("Access denied.")
    return gap


def update_content_gap(
    db: Session,
    gap_id: UUID,
    user_id: UUID,
    competitor_position: int | None = None,
    our_position: int | None = None,
    search_volume: int | None = None,
    keyword_difficulty: int | None = None,
    status: str | None = None,
) -> ContentGap:
    """Update a content gap record."""
    gap = get_content_gap(db, gap_id, user_id)
    if competitor_position is not None:
        gap.competitor_position = competitor_position
    if our_position is not None:
        gap.our_position = our_position
    if search_volume is not None:
        gap.search_volume = search_volume
    if keyword_difficulty is not None:
        gap.keyword_difficulty = keyword_difficulty
    if status is not None:
        gap.status = status
    db.commit()
    db.refresh(gap)
    return gap


def delete_content_gap(db: Session, gap_id: UUID, user_id: UUID) -> None:
    """Delete a content gap, verifying ownership."""
    gap = get_content_gap(db, gap_id, user_id)
    db.delete(gap)
    db.commit()


def generate_brief_from_gap(
    db: Session,
    gap_id: UUID,
    user_id: UUID,
    property_id: UUID,
    title: str | None = None,
    author_name: str | None = None,
) -> dict[str, Any]:
    """Generate a Blog Studio brief from a content gap keyword.

    Links the generated brief back to the gap and creates a ContentDraft.
    Returns the brief dict plus the draft id if a draft was created.
    """
    gap = get_content_gap(db, gap_id, user_id)

    # Use the gap keyword as the target keyword for the brief
    target_keyword = gap.keyword
    brief_title = title or f"Content Brief: {target_keyword}"

    brief = generate_content_brief(
        target_keyword=target_keyword,
        title=brief_title,
        internal_link_targets=[],
        author_name=author_name,
    )

    # Update gap status to in_progress
    gap.status = "in_progress"
    db.commit()

    # Create a content draft linked to this gap
    draft = ContentDraft(
        property_id=property_id,
        title=brief_title,
        target_keyword=target_keyword,
        markdown_body="",
        eeat_score=None,
        aeo_readiness_score=None,
        pre_publish_checks_json={},
        status="draft",
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)

    # Link draft to gap
    gap.content_draft_id = draft.id
    db.commit()

    return {
        "brief": brief,
        "draft_id": str(draft.id),
        "gap_id": str(gap.id),
        "target_keyword": target_keyword,
    }


def import_competitor_gaps(
    db: Session,
    user_id: UUID,
    competitor_id: UUID,
) -> list[ContentGap]:
    """Import all keyword gaps from a competitor as content gap opportunities.

    Creates ContentGap records from CompetitorKeywordGap entries for the given
    competitor, skipping any keywords already tracked.
    """
    comp = db.get(Competitor, competitor_id)
    if comp is None or comp.user_id != user_id:
        raise ContentGapError("Competitor not found or access denied.")

    existing_gaps = db.scalars(
        select(ContentGap.keyword).where(ContentGap.user_id == user_id)
    ).all()
    existing_keywords = {g.lower() for g in existing_gaps}

    competitor_gaps = db.scalars(
        select(CompetitorKeywordGap).where(
            CompetitorKeywordGap.competitor_id == competitor_id
        )
    ).all()

    created: list[ContentGap] = []
    for cg in competitor_gaps:
        if cg.keyword.lower() in existing_keywords:
            continue
        gap = ContentGap(
            user_id=user_id,
            competitor_id=competitor_id,
            keyword=cg.keyword.lower(),
            competitor_position=cg.competitor_position,
            our_position=cg.our_position,
            search_volume=None,
            keyword_difficulty=None,
            status="identified",
        )
        db.add(gap)
        created.append(gap)

    if created:
        db.commit()
        for g in created:
            db.refresh(g)

    return created


__all__ = [
    "ContentGapError",
    "list_content_gaps",
    "add_content_gap",
    "get_content_gap",
    "update_content_gap",
    "delete_content_gap",
    "generate_brief_from_gap",
    "import_competitor_gaps",
]
