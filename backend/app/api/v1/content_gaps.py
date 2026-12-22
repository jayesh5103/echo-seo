"""Content Gap Analysis API endpoints.

All endpoints are tenant-scoped: users can only manage their own content gaps.
Bridges to Blog Studio brief generation for content creation.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import User
from app.services.content_gaps import ContentGapError
from app.services.content_gaps.service import (
    add_content_gap,
    delete_content_gap,
    generate_brief_from_gap,
    get_content_gap,
    import_competitor_gaps,
    list_content_gaps,
    update_content_gap,
)

router = APIRouter(prefix="/api/v1/content-gaps", tags=["content-gaps"])


@router.get("", response_model=list[dict[str, Any]])
def list_user_content_gaps(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    """List all content gaps for the current user."""
    gaps = list_content_gaps(db, current_user.id, status=status)
    return [
        {
            "id": str(g.id),
            "keyword": g.keyword,
            "competitor_id": str(g.competitor_id) if g.competitor_id else None,
            "competitor_name": g.competitor.name if g.competitor else None,
            "competitor_position": g.competitor_position,
            "our_position": g.our_position,
            "search_volume": g.search_volume,
            "keyword_difficulty": g.keyword_difficulty,
            "status": g.status,
            "content_draft_id": str(g.content_draft_id) if g.content_draft_id else None,
            "created_at": g.created_at.isoformat(),
            "updated_at": g.updated_at.isoformat(),
        }
        for g in gaps
    ]


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
def create_content_gap(
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add a new content gap opportunity.

    Body: { "keyword": "...", "competitor_id": "...", "competitor_position": 3,
    "our_position": null, "search_volume": null, "keyword_difficulty": null,
    "status": "identified" }
    """
    keyword = payload.get("keyword", "").strip()
    if not keyword:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="keyword is required",
        )

    competitor_id = None
    if payload.get("competitor_id"):
        try:
            competitor_id = UUID(payload["competitor_id"])
        except (ValueError, KeyError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid competitor_id",
            ) from None

    try:
        gap = add_content_gap(
            db,
            current_user.id,
            keyword=keyword,
            competitor_id=competitor_id,
            competitor_position=payload.get("competitor_position"),
            our_position=payload.get("our_position"),
            search_volume=payload.get("search_volume"),
            keyword_difficulty=payload.get("keyword_difficulty"),
            status=payload.get("status", "identified"),
        )
    except ContentGapError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return {
        "id": str(gap.id),
        "keyword": gap.keyword,
        "competitor_id": str(gap.competitor_id) if gap.competitor_id else None,
        "competitor_position": gap.competitor_position,
        "our_position": gap.our_position,
        "search_volume": gap.search_volume,
        "keyword_difficulty": gap.keyword_difficulty,
        "status": gap.status,
        "created_at": gap.created_at.isoformat(),
    }


@router.get("/{gap_id}", response_model=dict[str, Any])
def get_content_gap_endpoint(
    gap_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Get a single content gap by ID."""
    try:
        gap = get_content_gap(db, gap_id, current_user.id)
    except ContentGapError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "id": str(gap.id),
        "keyword": gap.keyword,
        "competitor_id": str(gap.competitor_id) if gap.competitor_id else None,
        "competitor_name": gap.competitor.name if gap.competitor else None,
        "competitor_position": gap.competitor_position,
        "our_position": gap.our_position,
        "search_volume": gap.search_volume,
        "keyword_difficulty": gap.keyword_difficulty,
        "status": gap.status,
        "content_draft_id": str(gap.content_draft_id) if gap.content_draft_id else None,
        "created_at": gap.created_at.isoformat(),
        "updated_at": gap.updated_at.isoformat(),
    }


@router.patch("/{gap_id}", response_model=dict[str, Any])
def update_content_gap_endpoint(
    gap_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Update a content gap record."""
    try:
        gap = update_content_gap(
            db,
            gap_id,
            current_user.id,
            competitor_position=payload.get("competitor_position"),
            our_position=payload.get("our_position"),
            search_volume=payload.get("search_volume"),
            keyword_difficulty=payload.get("keyword_difficulty"),
            status=payload.get("status"),
        )
    except ContentGapError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "id": str(gap.id),
        "keyword": gap.keyword,
        "competitor_position": gap.competitor_position,
        "our_position": gap.our_position,
        "search_volume": gap.search_volume,
        "keyword_difficulty": gap.keyword_difficulty,
        "status": gap.status,
        "updated_at": gap.updated_at.isoformat(),
    }


@router.delete("/{gap_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_content_gap(
    gap_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete a content gap, verifying ownership."""
    try:
        delete_content_gap(db, gap_id, current_user.id)
    except ContentGapError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "/{gap_id}/brief",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
def create_brief_from_gap(
    gap_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Generate a Blog Studio brief from a content gap keyword.

    Body: { "property_id": "...", "title": "...", "author_name": "..." }
    """
    try:
        get_content_gap(db, gap_id, current_user.id)
    except ContentGapError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    property_id = payload.get("property_id")
    if not property_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="property_id is required",
        )
    try:
        property_uuid = UUID(property_id)
    except (ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid property_id",
        ) from None

    try:
        result = generate_brief_from_gap(
            db,
            gap_id,
            current_user.id,
            property_uuid,
            title=payload.get("title"),
            author_name=payload.get("author_name"),
        )
    except ContentGapError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return result


@router.post(
    "/competitors/{competitor_id}/import",
    response_model=list[dict[str, Any]],
)
def import_gaps_from_competitor(
    competitor_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """Import all keyword gaps from a competitor as content gap opportunities."""
    try:
        created = import_competitor_gaps(db, current_user.id, competitor_id)
    except ContentGapError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return [
        {
            "id": str(g.id),
            "keyword": g.keyword,
            "competitor_position": g.competitor_position,
            "our_position": g.our_position,
            "status": g.status,
        }
        for g in created
    ]
