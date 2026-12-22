"""Competitor Intelligence API endpoints.

All endpoints are tenant-scoped: users can only manage their own competitors.
Alert delivery is in-app only (no email/Slack webhooks in this phase).
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.celery_app import celery_app
from app.core.database import get_db
from app.models.entities import User
from app.services.competitor import CompetitorError
from app.services.competitor.service import (
    add_competitor,
    crawl_competitor,
    delete_competitor,
    get_competitor,
    get_keyword_gaps,
    get_snapshots,
    list_competitors,
    upsert_keyword_gap,
)

router = APIRouter(prefix="/api/v1/competitors", tags=["competitors"])


@router.get("", response_model=list[dict[str, Any]])
def list_user_competitors(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """List all competitors for the current user with their latest snapshot."""
    competitors = list_competitors(db, current_user.id)
    result: list[dict[str, Any]] = []
    for comp in competitors:
        latest_snapshot = comp.snapshots[0] if comp.snapshots else None
        result.append(
            {
                "id": str(comp.id),
                "name": comp.name,
                "domain": comp.domain,
                "created_at": comp.created_at.isoformat(),
                "latest_snapshot": {
                    "id": str(latest_snapshot.id),
                    "seo_score": latest_snapshot.seo_score,
                    "wcag_score": latest_snapshot.wcag_score,
                    "geo_score": latest_snapshot.geo_score,
                    "title": latest_snapshot.title,
                    "h1": latest_snapshot.h1,
                    "word_count": latest_snapshot.word_count,
                    "has_schema": latest_snapshot.has_schema,
                    "captured_at": latest_snapshot.captured_at.isoformat(),
                }
                if latest_snapshot
                else None,
            }
        )
    return result


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
def create_competitor(
    payload: dict[str, str],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add a new competitor to track.

    Body: { "name": "Competitor Name", "domain": "example.com" }
    """
    name = payload.get("name", "").strip()
    domain = payload.get("domain", "").strip()
    if not name or not domain:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="name and domain are required",
        )
    try:
        comp = add_competitor(db, current_user.id, name, domain)
    except CompetitorError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return {
        "id": str(comp.id),
        "name": comp.name,
        "domain": comp.domain,
        "created_at": comp.created_at.isoformat(),
    }


@router.delete("/{competitor_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_competitor(
    competitor_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Remove a competitor (ownership verified)."""
    try:
        delete_competitor(db, competitor_id, current_user.id)
    except CompetitorError as exc:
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
    "/{competitor_id}/crawl",
    response_model=dict[str, Any],
    status_code=status.HTTP_202_ACCEPTED,
)
def manual_crawl_competitor(
    competitor_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Manually trigger a crawl of a single competitor."""
    try:
        get_competitor(db, competitor_id, current_user.id)
    except CompetitorError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    snapshot = crawl_competitor(db, competitor_id)
    return {
        "id": str(snapshot.id),
        "competitor_id": str(competitor_id),
        "seo_score": snapshot.seo_score,
        "wcag_score": snapshot.wcag_score,
        "geo_score": snapshot.geo_score,
        "captured_at": snapshot.captured_at.isoformat(),
    }


@router.get("/{competitor_id}/snapshots", response_model=list[dict[str, Any]])
def get_competitor_snapshots(
    competitor_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=10, ge=1, le=50),
) -> list[dict[str, Any]]:
    """Get historical snapshots for a competitor."""
    try:
        get_competitor(db, competitor_id, current_user.id)
    except CompetitorError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    snapshots = get_snapshots(db, competitor_id, limit=limit)
    return [
        {
            "id": str(s.id),
            "seo_score": s.seo_score,
            "wcag_score": s.wcag_score,
            "geo_score": s.geo_score,
            "title": s.title,
            "h1": s.h1,
            "word_count": s.word_count,
            "has_schema": s.has_schema,
            "captured_at": s.captured_at.isoformat(),
        }
        for s in snapshots
    ]


@router.get("/{competitor_id}/gaps", response_model=list[dict[str, Any]])
def get_competitor_gaps(
    competitor_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """Get keyword gaps for a competitor.

    Positions may be null because Google Search Console only returns
    *your* site's data — competitor positions require manual SERP checks.
    """
    try:
        get_competitor(db, competitor_id, current_user.id)
    except CompetitorError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    gaps = get_keyword_gaps(db, competitor_id)
    return [
        {
            "id": str(g.id),
            "keyword": g.keyword,
            "competitor_position": g.competitor_position,
            "our_position": g.our_position,
            "status": g.status,
        }
        for g in gaps
    ]


@router.post(
    "/{competitor_id}/gaps", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED
)
def add_competitor_gap(
    competitor_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Manually add or update a keyword gap for a competitor.

    Body: { "keyword": "...", "competitor_position": 3, "our_position": null,
    "status": "identified" }
    """
    try:
        get_competitor(db, competitor_id, current_user.id)
    except CompetitorError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    keyword = payload.get("keyword", "").strip()
    if not keyword:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="keyword is required",
        )

    gap = upsert_keyword_gap(
        db,
        competitor_id,
        keyword=keyword,
        competitor_position=payload.get("competitor_position"),
        our_position=payload.get("our_position"),
        status=payload.get("status", "identified"),
    )
    return {
        "id": str(gap.id),
        "keyword": gap.keyword,
        "competitor_position": gap.competitor_position,
        "our_position": gap.our_position,
        "status": gap.status,
    }


@router.post("/crawl-all", response_model=dict[str, Any])
def trigger_crawl_all_competitors(
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, Any]:
    """Manually trigger the Celery task to crawl all competitors (admin/debug)."""
    result = celery_app.send_task(
        "app.workers.competitor_crawler.crawl_all_competitors"
    )
    return {"task_id": result.id, "status": "sent"}
