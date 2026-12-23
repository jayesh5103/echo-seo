"""Client Portal API endpoints.

All endpoints are tenant-scoped: agency users can only manage their own
client portals. A separate subdomain-based endpoint serves the public
client-facing portal (read-only).
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import User
from app.services.client_portal import ClientPortalError
from app.services.client_portal.service import (
    add_portal_property,
    create_client_portal,
    delete_client_portal,
    get_client_portal,
    get_client_portal_by_subdomain,
    get_portal_properties,
    list_client_portals,
    remove_portal_property,
    update_client_portal,
)

router = APIRouter(prefix="/api/v1/client-portals", tags=["client-portals"])


@router.get("", response_model=list[dict[str, Any]])
def list_user_client_portals(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """List all client portals for the current agency user."""
    portals = list_client_portals(db, current_user.id)
    return [
        {
            "id": str(p.id),
            "subdomain": p.subdomain,
            "brand_name": p.brand_name,
            "brand_color": p.brand_color,
            "logo_url": p.logo_url,
            "is_active": p.is_active,
            "created_at": p.created_at.isoformat(),
            "updated_at": p.updated_at.isoformat(),
        }
        for p in portals
    ]


@router.post(
    "", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED
)
def create_client_portal_endpoint(
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Create a new client portal.

    Body: { "subdomain": "...", "brand_name": "...", "brand_color": "...",
    "logo_url": "..." }
    """
    subdomain = payload.get("subdomain", "").strip()
    brand_name = payload.get("brand_name", "").strip()

    if not subdomain or not brand_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="subdomain and brand_name are required",
        )

    try:
        portal = create_client_portal(
            db,
            current_user.id,
            subdomain=subdomain,
            brand_name=brand_name,
            brand_color=payload.get("brand_color"),
            logo_url=payload.get("logo_url"),
        )
    except ClientPortalError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return {
        "id": str(portal.id),
        "subdomain": portal.subdomain,
        "brand_name": portal.brand_name,
        "brand_color": portal.brand_color,
        "logo_url": portal.logo_url,
        "is_active": portal.is_active,
        "created_at": portal.created_at.isoformat(),
    }


@router.get("/{portal_id}", response_model=dict[str, Any])
def get_client_portal_endpoint(
    portal_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Get a single client portal by ID."""
    try:
        portal = get_client_portal(db, portal_id, current_user.id)
    except ClientPortalError as exc:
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
        "id": str(portal.id),
        "subdomain": portal.subdomain,
        "brand_name": portal.brand_name,
        "brand_color": portal.brand_color,
        "logo_url": portal.logo_url,
        "is_active": portal.is_active,
        "created_at": portal.created_at.isoformat(),
        "updated_at": portal.updated_at.isoformat(),
    }


@router.patch("/{portal_id}", response_model=dict[str, Any])
def update_client_portal_endpoint(
    portal_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Update a client portal's branding or active status."""
    try:
        portal = update_client_portal(
            db,
            portal_id,
            current_user.id,
            brand_name=payload.get("brand_name"),
            brand_color=payload.get("brand_color"),
            logo_url=payload.get("logo_url"),
            is_active=payload.get("is_active"),
        )
    except ClientPortalError as exc:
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
        "id": str(portal.id),
        "subdomain": portal.subdomain,
        "brand_name": portal.brand_name,
        "brand_color": portal.brand_color,
        "logo_url": portal.logo_url,
        "is_active": portal.is_active,
        "updated_at": portal.updated_at.isoformat(),
    }


@router.delete("/{portal_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_client_portal(
    portal_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete a client portal, verifying ownership."""
    try:
        delete_client_portal(db, portal_id, current_user.id)
    except ClientPortalError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------------------------
# Portal properties
# ---------------------------------------------------------------------------

@router.get("/{portal_id}/properties", response_model=list[dict[str, Any]])
def get_portal_properties_endpoint(
    portal_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """Get all properties linked to a client portal."""
    try:
        get_client_portal(db, portal_id, current_user.id)
    except ClientPortalError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    links = get_portal_properties(db, portal_id, current_user.id)
    return [
        {
            "id": str(link.id),
            "portal_id": str(link.portal_id),
            "property_id": str(link.property_id),
            "created_at": link.created_at.isoformat(),
        }
        for link in links
    ]


@router.post(
    "/{portal_id}/properties",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
def add_portal_property_endpoint(
    portal_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add a property to a client portal's visible properties.

    Body: { "property_id": "..." }
    """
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
        link = add_portal_property(db, portal_id, current_user.id, property_uuid)
    except ClientPortalError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return {
        "id": str(link.id),
        "portal_id": str(link.portal_id),
        "property_id": str(link.property_id),
    }


@router.delete(
    "/{portal_id}/properties/{property_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_portal_property_endpoint(
    portal_id: UUID,
    property_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Remove a property from a client portal."""
    try:
        remove_portal_property(db, portal_id, current_user.id, property_id)
    except ClientPortalError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------------------------
# Public portal (subdomain-based, read-only)
# ---------------------------------------------------------------------------

@router.get("/public/{subdomain}", response_model=dict[str, Any])
def get_public_portal(
    subdomain: str,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Get a client portal by subdomain (public, read-only)."""
    portal = get_client_portal_by_subdomain(db, subdomain)
    if portal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client portal not found.",
        )

    return {
        "id": str(portal.id),
        "subdomain": portal.subdomain,
        "brand_name": portal.brand_name,
        "brand_color": portal.brand_color,
        "logo_url": portal.logo_url,
        "is_active": portal.is_active,
    }
