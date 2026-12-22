"""Service layer for Local SEO.

Handles local business profiles, NAP citation consistency tracking,
and local pack ranking snapshots.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import (
    LocalBusiness,
    LocalCitation,
    LocalRanking,
)


class LocalSEOError(Exception):
    """Raised when a local SEO operation fails."""


def add_local_business(
    db: Session,
    user_id: UUID,
    business_name: str,
    category: str | None = None,
    address: str | None = None,
    phone: str | None = None,
    website: str | None = None,
    google_business_profile_url: str | None = None,
    rating: float | None = None,
    review_count: int = 0,
    property_id: UUID | None = None,
) -> LocalBusiness:
    """Add a new local business profile for a user."""
    # Verify property ownership if provided
    if property_id is not None:
        from app.models.entities import Property

        prop = db.get(Property, property_id)
        if prop is None or prop.user_id != user_id:
            raise LocalSEOError("Property not found or access denied.")

    # Check for duplicate business name
    existing = db.scalar(
        select(LocalBusiness).where(
            LocalBusiness.user_id == user_id,
            LocalBusiness.business_name == business_name.strip(),
        )
    )
    if existing is not None:
        raise LocalSEOError(f"Local business '{business_name}' is already tracked.")

    business = LocalBusiness(
        user_id=user_id,
        property_id=property_id,
        business_name=business_name.strip(),
        category=category,
        address=address,
        phone=phone,
        website=website,
        google_business_profile_url=google_business_profile_url,
        rating=rating,
        review_count=review_count,
    )
    db.add(business)
    db.commit()
    db.refresh(business)
    return business


def list_local_businesses(db: Session, user_id: UUID) -> list[LocalBusiness]:
    """List all local businesses for a user."""
    stmt = (
        select(LocalBusiness)
        .where(LocalBusiness.user_id == user_id)
        .options(selectinload(LocalBusiness.citations))
        .options(selectinload(LocalBusiness.rankings))
        .order_by(LocalBusiness.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_local_business(
    db: Session, business_id: UUID, user_id: UUID
) -> LocalBusiness:
    """Get a single local business by ID, verifying ownership."""
    business = db.get(LocalBusiness, business_id)
    if business is None:
        raise LocalSEOError("Local business not found.")
    if business.user_id != user_id:
        raise LocalSEOError("Access denied.")
    return business


def update_local_business(
    db: Session,
    business_id: UUID,
    user_id: UUID,
    category: str | None = None,
    address: str | None = None,
    phone: str | None = None,
    website: str | None = None,
    google_business_profile_url: str | None = None,
    rating: float | None = None,
    review_count: int | None = None,
) -> LocalBusiness:
    """Update a local business profile."""
    business = get_local_business(db, business_id, user_id)
    if category is not None:
        business.category = category
    if address is not None:
        business.address = address
    if phone is not None:
        business.phone = phone
    if website is not None:
        business.website = website
    if google_business_profile_url is not None:
        business.google_business_profile_url = google_business_profile_url
    if rating is not None:
        business.rating = rating
    if review_count is not None:
        business.review_count = review_count
    db.commit()
    db.refresh(business)
    return business


def delete_local_business(db: Session, business_id: UUID, user_id: UUID) -> None:
    """Delete a local business, verifying ownership."""
    business = get_local_business(db, business_id, user_id)
    db.delete(business)
    db.commit()


def add_citation(
    db: Session,
    business_id: UUID,
    user_id: UUID,
    directory: str,
    url: str | None = None,
    business_name_on_listing: str | None = None,
    address_on_listing: str | None = None,
    phone_on_listing: str | None = None,
    status: str = "consistent",
    notes: str | None = None,
) -> LocalCitation:
    """Add or update a directory citation for a local business."""
    get_local_business(db, business_id, user_id)  # verify ownership

    # Check for existing citation for this directory
    existing = db.scalar(
        select(LocalCitation).where(
            LocalCitation.local_business_id == business_id,
            LocalCitation.directory == directory,
        )
    )
    if existing is not None:
        existing.url = url
        existing.business_name_on_listing = business_name_on_listing
        existing.address_on_listing = address_on_listing
        existing.phone_on_listing = phone_on_listing
        existing.status = status
        existing.notes = notes
        db.commit()
        db.refresh(existing)
        return existing

    citation = LocalCitation(
        local_business_id=business_id,
        directory=directory,
        url=url,
        business_name_on_listing=business_name_on_listing,
        address_on_listing=address_on_listing,
        phone_on_listing=phone_on_listing,
        status=status,
        notes=notes,
    )
    db.add(citation)
    db.commit()
    db.refresh(citation)
    return citation


def get_citations(
    db: Session, business_id: UUID, user_id: UUID
) -> list[LocalCitation]:
    """Get all citations for a local business."""
    get_local_business(db, business_id, user_id)  # verify ownership
    stmt = (
        select(LocalCitation)
        .where(LocalCitation.local_business_id == business_id)
        .order_by(LocalCitation.directory.asc())
    )
    return list(db.scalars(stmt).all())


def add_ranking(
    db: Session,
    business_id: UUID,
    user_id: UUID,
    keyword: str,
    map_pack_position: int | None = None,
    organic_position: int | None = None,
) -> LocalRanking:
    """Add a local pack ranking snapshot."""
    get_local_business(db, business_id, user_id)  # verify ownership

    ranking = LocalRanking(
        local_business_id=business_id,
        keyword=keyword.strip(),
        map_pack_position=map_pack_position,
        organic_position=organic_position,
    )
    db.add(ranking)
    db.commit()
    db.refresh(ranking)
    return ranking


def get_rankings(
    db: Session, business_id: UUID, user_id: UUID, limit: int = 50
) -> list[LocalRanking]:
    """Get ranking history for a local business, most recent first."""
    get_local_business(db, business_id, user_id)  # verify ownership
    stmt = (
        select(LocalRanking)
        .where(LocalRanking.local_business_id == business_id)
        .order_by(LocalRanking.captured_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def get_nap_consistency_summary(
    db: Session, business_id: UUID, user_id: UUID
) -> dict[str, Any]:
    """Return NAP consistency summary for a local business."""
    get_local_business(db, business_id, user_id)  # verify ownership
    citations = db.scalars(
        select(LocalCitation).where(
            LocalCitation.local_business_id == business_id
        )
    ).all()

    total = len(citations)
    consistent = sum(1 for c in citations if c.status == "consistent")
    inconsistent = sum(1 for c in citations if c.status == "inconsistent")
    missing = sum(1 for c in citations if c.status == "missing")

    consistency_pct = round((consistent / total) * 100, 1) if total > 0 else 0.0

    return {
        "total_citations": total,
        "consistent": consistent,
        "inconsistent": inconsistent,
        "missing": missing,
        "consistency_pct": consistency_pct,
    }


__all__ = [
    "LocalSEOError",
    "add_local_business",
    "list_local_businesses",
    "get_local_business",
    "update_local_business",
    "delete_local_business",
    "add_citation",
    "get_citations",
    "add_ranking",
    "get_rankings",
    "get_nap_consistency_summary",
]
