"""Property CRUD endpoints for websites, blogs, e-commerce, and local sites."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.url_safety import URLSafetyError, validate_url_syntax
from app.models.entities import Property, User
from app.schemas.property import (
    PropertyCreateRequest,
    PropertyResponse,
    PropertyUpdateRequest,
    normalize_property_root_url,
)

router = APIRouter(prefix="/api/v1/properties", tags=["properties"])


def _get_owned_property(db: Session, user: User, property_id: uuid.UUID) -> Property:
    prop = db.scalar(
        select(Property).where(Property.id == property_id, Property.user_id == user.id)
    )
    if prop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )
    return prop


@router.get("", response_model=list[PropertyResponse])
def list_properties(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[PropertyResponse]:
    """List all properties owned by the authenticated user."""
    items = db.scalars(
        select(Property)
        .where(Property.user_id == current_user.id)
        .order_by(Property.created_at.desc())
    ).all()
    return [PropertyResponse.model_validate(item) for item in items]


@router.post("", response_model=PropertyResponse, status_code=status.HTTP_201_CREATED)
def create_property(
    payload: PropertyCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PropertyResponse:
    """Register a new website, blog, or store property."""
    try:
        canonical_url, domain = normalize_property_root_url(payload.root_url)
        validate_url_syntax(canonical_url)
    except (ValueError, URLSafetyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    existing = db.scalar(
        select(Property).where(
            Property.user_id == current_user.id,
            Property.root_url == canonical_url,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already registered this URL",
        )

    prop = Property(
        user_id=current_user.id,
        name=payload.name,
        root_url=canonical_url,
        normalized_domain=domain,
        asset_type=payload.asset_type,
        gsc_property_uri=payload.gsc_property_uri,
        ga4_property_id=payload.ga4_property_id,
    )
    db.add(prop)
    db.commit()
    db.refresh(prop)
    return PropertyResponse.model_validate(prop)


@router.get("/{property_id}", response_model=PropertyResponse)
def get_property(
    property_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PropertyResponse:
    """Retrieve a single property owned by the current user."""
    prop = _get_owned_property(db, current_user, property_id)
    return PropertyResponse.model_validate(prop)


@router.patch("/{property_id}", response_model=PropertyResponse)
def update_property(
    property_id: uuid.UUID,
    payload: PropertyUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PropertyResponse:
    """Update property metadata or bound GSC/GA4 identifiers."""
    prop = _get_owned_property(db, current_user, property_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "name" and isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Property name cannot be blank",
                )
            setattr(prop, field, stripped)
        else:
            setattr(prop, field, value)

    db.commit()
    db.refresh(prop)
    return PropertyResponse.model_validate(prop)


@router.delete("/{property_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_property(
    property_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete a property and cascade its audit/telemetry data."""
    prop = _get_owned_property(db, current_user, property_id)
    db.delete(prop)
    db.commit()
