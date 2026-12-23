"""Service layer for White-label Client Portal.

Handles client portal configuration and property visibility for agency
white-label dashboards.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import ClientPortal, ClientPortalProperty, Property


class ClientPortalError(Exception):
    """Raised when a client portal operation fails."""


def create_client_portal(
    db: Session,
    agency_user_id: UUID,
    subdomain: str,
    brand_name: str,
    brand_color: str | None = None,
    logo_url: str | None = None,
) -> ClientPortal:
    """Create a new client portal for an agency user."""
    # Verify subdomain uniqueness
    existing = db.scalar(
        select(ClientPortal).where(ClientPortal.subdomain == subdomain.strip().lower())
    )
    if existing is not None:
        raise ClientPortalError(f"Subdomain '{subdomain}' is already taken.")

    portal = ClientPortal(
        agency_user_id=agency_user_id,
        subdomain=subdomain.strip().lower(),
        brand_name=brand_name.strip(),
        brand_color=brand_color,
        logo_url=logo_url,
    )
    db.add(portal)
    db.commit()
    db.refresh(portal)
    return portal


def list_client_portals(db: Session, agency_user_id: UUID) -> list[ClientPortal]:
    """List all client portals for an agency user."""
    stmt = (
        select(ClientPortal)
        .where(ClientPortal.agency_user_id == agency_user_id)
        .order_by(ClientPortal.created_at.desc())
        .options(selectinload(ClientPortal.properties))
    )
    return list(db.scalars(stmt).all())


def get_client_portal(
    db: Session, portal_id: UUID, agency_user_id: UUID
) -> ClientPortal:
    """Get a single client portal by ID, verifying ownership."""
    portal = db.get(ClientPortal, portal_id)
    if portal is None:
        raise ClientPortalError("Client portal not found.")
    if portal.agency_user_id != agency_user_id:
        raise ClientPortalError("Access denied.")
    return portal


def get_client_portal_by_subdomain(
    db: Session, subdomain: str
) -> ClientPortal | None:
    """Get a client portal by subdomain (for tenant routing)."""
    stmt = select(ClientPortal).where(
        ClientPortal.subdomain == subdomain.strip().lower(),
        ClientPortal.is_active == True,  # noqa: E712
    )
    return db.scalar(stmt)


def update_client_portal(
    db: Session,
    portal_id: UUID,
    agency_user_id: UUID,
    brand_name: str | None = None,
    brand_color: str | None = None,
    logo_url: str | None = None,
    is_active: bool | None = None,
) -> ClientPortal:
    """Update a client portal's branding or active status."""
    portal = get_client_portal(db, portal_id, agency_user_id)
    if brand_name is not None:
        portal.brand_name = brand_name.strip()
    if brand_color is not None:
        portal.brand_color = brand_color
    if logo_url is not None:
        portal.logo_url = logo_url
    if is_active is not None:
        portal.is_active = is_active
    db.commit()
    db.refresh(portal)
    return portal


def delete_client_portal(
    db: Session, portal_id: UUID, agency_user_id: UUID
) -> None:
    """Delete a client portal, verifying ownership."""
    portal = get_client_portal(db, portal_id, agency_user_id)
    db.delete(portal)
    db.commit()


def add_portal_property(
    db: Session,
    portal_id: UUID,
    agency_user_id: UUID,
    property_id: UUID,
) -> ClientPortalProperty:
    """Add a property to a client portal's visible properties."""
    get_client_portal(db, portal_id, agency_user_id)  # verify ownership
    prop = db.get(Property, property_id)
    if prop is None or prop.user_id != agency_user_id:
        raise ClientPortalError("Property not found or access denied.")

    # Check for existing link
    existing = db.scalar(
        select(ClientPortalProperty).where(
            ClientPortalProperty.portal_id == portal_id,
            ClientPortalProperty.property_id == property_id,
        )
    )
    if existing is not None:
        raise ClientPortalError("Property already added to portal.")

    link = ClientPortalProperty(
        portal_id=portal_id,
        property_id=property_id,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def remove_portal_property(
    db: Session,
    portal_id: UUID,
    agency_user_id: UUID,
    property_id: UUID,
) -> None:
    """Remove a property from a client portal."""
    get_client_portal(db, portal_id, agency_user_id)
    link = db.scalar(
        select(ClientPortalProperty).where(
            ClientPortalProperty.portal_id == portal_id,
            ClientPortalProperty.property_id == property_id,
        )
    )
    if link is None:
        raise ClientPortalError("Property not found in portal.")
    db.delete(link)
    db.commit()


def get_portal_properties(
    db: Session, portal_id: UUID, agency_user_id: UUID
) -> list[ClientPortalProperty]:
    """Get all properties linked to a client portal."""
    get_client_portal(db, portal_id, agency_user_id)
    stmt = (
        select(ClientPortalProperty)
        .where(ClientPortalProperty.portal_id == portal_id)
        .order_by(ClientPortalProperty.created_at.asc())
    )
    return list(db.scalars(stmt).all())


__all__ = [
    "ClientPortalError",
    "create_client_portal",
    "list_client_portals",
    "get_client_portal",
    "get_client_portal_by_subdomain",
    "update_client_portal",
    "delete_client_portal",
    "add_portal_property",
    "remove_portal_property",
    "get_portal_properties",
]
