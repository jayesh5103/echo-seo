"""Service layer for Integrations.

Manages third-party platform integrations (WordPress, Shopify, etc.)
with encrypted configuration storage.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Integration


class IntegrationError(Exception):
    """Raised when an integration operation fails."""


def add_integration(
    db: Session,
    user_id: UUID,
    integration_type: str,
    config_encrypted: str,
) -> Integration:
    """Add a new integration for a user."""
    existing = db.scalar(
        select(Integration).where(
            Integration.user_id == user_id,
            Integration.integration_type == integration_type,
        )
    )
    if existing is not None:
        raise IntegrationError(f"Integration '{integration_type}' already exists.")

    integration = Integration(
        user_id=user_id,
        integration_type=integration_type,
        config_encrypted=config_encrypted,
    )
    db.add(integration)
    db.commit()
    db.refresh(integration)
    return integration


def list_integrations(db: Session, user_id: UUID) -> list[Integration]:
    """List all integrations for a user."""
    stmt = (
        select(Integration)
        .where(Integration.user_id == user_id)
        .order_by(Integration.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_integration(db: Session, integration_id: UUID, user_id: UUID) -> Integration:
    """Get a single integration by ID, verifying ownership."""
    integration = db.get(Integration, integration_id)
    if integration is None:
        raise IntegrationError("Integration not found.")
    if integration.user_id != user_id:
        raise IntegrationError("Access denied.")
    return integration


def update_integration(
    db: Session,
    integration_id: UUID,
    user_id: UUID,
    config_encrypted: str | None = None,
    enabled: bool | None = None,
) -> Integration:
    """Update an integration's config or enabled status."""
    integration = get_integration(db, integration_id, user_id)
    if config_encrypted is not None:
        integration.config_encrypted = config_encrypted
    if enabled is not None:
        integration.enabled = enabled
    db.commit()
    db.refresh(integration)
    return integration


def delete_integration(db: Session, integration_id: UUID, user_id: UUID) -> None:
    """Delete an integration, verifying ownership."""
    integration = get_integration(db, integration_id, user_id)
    db.delete(integration)
    db.commit()


def toggle_integration(
    db: Session,
    integration_id: UUID,
    user_id: UUID,
    enabled: bool,
) -> Integration:
    """Enable or disable an integration."""
    return update_integration(db, integration_id, user_id, enabled=enabled)


__all__ = [
    "IntegrationError",
    "add_integration",
    "list_integrations",
    "get_integration",
    "update_integration",
    "delete_integration",
    "toggle_integration",
]
