"""Local SEO API endpoints.

All endpoints are tenant-scoped: users can only manage their own local businesses.
Alert delivery is in-app only.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import User
from app.services.local_seo import LocalSEOError
from app.services.local_seo.service import (
    add_citation,
    add_local_business,
    add_ranking,
    delete_local_business,
    get_citations,
    get_local_business,
    get_nap_consistency_summary,
    get_rankings,
    list_local_businesses,
    update_local_business,
)

router = APIRouter(prefix="/api/v1/local-seo", tags=["local-seo"])


@router.get("", response_model=list[dict[str, Any]])
def list_user_local_businesses(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """List all local businesses for the current user."""
    businesses = list_local_businesses(db, current_user.id)
    return [
        {
            "id": str(b.id),
            "business_name": b.business_name,
            "category": b.category,
            "address": b.address,
            "phone": b.phone,
            "website": b.website,
            "google_business_profile_url": b.google_business_profile_url,
            "rating": b.rating,
            "review_count": b.review_count,
            "property_id": str(b.property_id) if b.property_id else None,
            "created_at": b.created_at.isoformat(),
            "updated_at": b.updated_at.isoformat(),
        }
        for b in businesses
    ]


@router.post(
    "", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED
)
def create_local_business(
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add a new local business profile.

    Body: { "business_name": "...", "category": "...", "address": "...",
    "phone": "...", "website": "...", "google_business_profile_url": "...",
    "rating": 4.5, "review_count": 120, "property_id": "..." }
    """
    business_name = payload.get("business_name", "").strip()
    if not business_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="business_name is required",
        )

    property_id = None
    if payload.get("property_id"):
        try:
            property_id = UUID(payload["property_id"])
        except (ValueError, KeyError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid property_id",
            ) from None

    try:
        business = add_local_business(
            db,
            current_user.id,
            business_name=business_name,
            category=payload.get("category"),
            address=payload.get("address"),
            phone=payload.get("phone"),
            website=payload.get("website"),
            google_business_profile_url=payload.get("google_business_profile_url"),
            rating=payload.get("rating"),
            review_count=payload.get("review_count", 0),
            property_id=property_id,
        )
    except LocalSEOError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return {
        "id": str(business.id),
        "business_name": business.business_name,
        "category": business.category,
        "address": business.address,
        "phone": business.phone,
        "website": business.website,
        "google_business_profile_url": business.google_business_profile_url,
        "rating": business.rating,
        "review_count": business.review_count,
        "property_id": str(business.property_id) if business.property_id else None,
        "created_at": business.created_at.isoformat(),
    }


@router.get("/{business_id}", response_model=dict[str, Any])
def get_local_business_endpoint(
    business_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Get a single local business by ID."""
    try:
        business = get_local_business(db, business_id, current_user.id)
    except LocalSEOError as exc:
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
        "id": str(business.id),
        "business_name": business.business_name,
        "category": business.category,
        "address": business.address,
        "phone": business.phone,
        "website": business.website,
        "google_business_profile_url": business.google_business_profile_url,
        "rating": business.rating,
        "review_count": business.review_count,
        "property_id": str(business.property_id) if business.property_id else None,
        "created_at": business.created_at.isoformat(),
        "updated_at": business.updated_at.isoformat(),
    }


@router.patch("/{business_id}", response_model=dict[str, Any])
def update_local_business_endpoint(
    business_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Update a local business profile."""
    try:
        business = update_local_business(
            db,
            business_id,
            current_user.id,
            category=payload.get("category"),
            address=payload.get("address"),
            phone=payload.get("phone"),
            website=payload.get("website"),
            google_business_profile_url=payload.get(
                "google_business_profile_url"
            ),
            rating=payload.get("rating"),
            review_count=payload.get("review_count"),
        )
    except LocalSEOError as exc:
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
        "id": str(business.id),
        "business_name": business.business_name,
        "category": business.category,
        "address": business.address,
        "phone": business.phone,
        "website": business.website,
        "google_business_profile_url": business.google_business_profile_url,
        "rating": business.rating,
        "review_count": business.review_count,
        "updated_at": business.updated_at.isoformat(),
    }


@router.delete("/{business_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_local_business(
    business_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete a local business, verifying ownership."""
    try:
        delete_local_business(db, business_id, current_user.id)
    except LocalSEOError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get("/{business_id}/citations", response_model=list[dict[str, Any]])
def get_local_citations(
    business_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """Get all directory citations for a local business."""
    try:
        get_local_business(db, business_id, current_user.id)
    except LocalSEOError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    citations = get_citations(db, business_id, current_user.id)
    return [
        {
            "id": str(c.id),
            "directory": c.directory,
            "url": c.url,
            "business_name_on_listing": c.business_name_on_listing,
            "address_on_listing": c.address_on_listing,
            "phone_on_listing": c.phone_on_listing,
            "status": c.status,
            "notes": c.notes,
            "checked_at": c.checked_at.isoformat(),
        }
        for c in citations
    ]


@router.post(
    "/{business_id}/citations",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
def add_local_citation(
    business_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add or update a directory citation for a local business.

    Body: { "directory": "...", "url": "...", "business_name_on_listing": "...",
    "address_on_listing": "...", "phone_on_listing": "...",
    "status": "consistent", "notes": "..." }
    """
    try:
        get_local_business(db, business_id, current_user.id)
    except LocalSEOError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    directory = payload.get("directory", "").strip()
    if not directory:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="directory is required",
        )

    try:
        citation = add_citation(
            db,
            business_id,
            current_user.id,
            directory=directory,
            url=payload.get("url"),
            business_name_on_listing=payload.get("business_name_on_listing"),
            address_on_listing=payload.get("address_on_listing"),
            phone_on_listing=payload.get("phone_on_listing"),
            status=payload.get("status", "consistent"),
            notes=payload.get("notes"),
        )
    except LocalSEOError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "id": str(citation.id),
        "directory": citation.directory,
        "url": citation.url,
        "business_name_on_listing": citation.business_name_on_listing,
        "address_on_listing": citation.address_on_listing,
        "phone_on_listing": citation.phone_on_listing,
        "status": citation.status,
        "notes": citation.notes,
        "checked_at": citation.checked_at.isoformat(),
    }


@router.get(
    "/{business_id}/nap-consistency", response_model=dict[str, Any]
)
def get_nap_consistency(
    business_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Get NAP consistency summary for a local business."""
    try:
        get_local_business(db, business_id, current_user.id)
    except LocalSEOError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return get_nap_consistency_summary(db, business_id, current_user.id)


@router.get("/{business_id}/rankings", response_model=list[dict[str, Any]])
def get_local_rankings(
    business_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, Any]]:
    """Get local pack ranking history for a local business."""
    try:
        get_local_business(db, business_id, current_user.id)
    except LocalSEOError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    rankings = get_rankings(db, business_id, current_user.id, limit=limit)
    return [
        {
            "id": str(r.id),
            "keyword": r.keyword,
            "map_pack_position": r.map_pack_position,
            "organic_position": r.organic_position,
            "captured_at": r.captured_at.isoformat(),
        }
        for r in rankings
    ]


@router.post(
    "/{business_id}/rankings",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
def add_local_ranking(
    business_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add a local pack ranking snapshot.

    Body: { "keyword": "...", "map_pack_position": 3, "organic_position": null }
    """
    try:
        get_local_business(db, business_id, current_user.id)
    except LocalSEOError as exc:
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

    try:
        ranking = add_ranking(
            db,
            business_id,
            current_user.id,
            keyword=keyword,
            map_pack_position=payload.get("map_pack_position"),
            organic_position=payload.get("organic_position"),
        )
    except LocalSEOError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "id": str(ranking.id),
        "keyword": ranking.keyword,
        "map_pack_position": ranking.map_pack_position,
        "organic_position": ranking.organic_position,
        "captured_at": ranking.captured_at.isoformat(),
    }
