"""Integrations API endpoints.

All endpoints are tenant-scoped: users can only manage their own integrations.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import User
from app.services.integrations import IntegrationError
from app.services.integrations.service import (
    add_integration,
    delete_integration,
    get_integration,
    list_integrations,
    toggle_integration,
    update_integration,
)

router = APIRouter(prefix="/api/v1/integrations", tags=["integrations"])


@router.get("", response_model=list[dict[str, Any]])
def list_user_integrations(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """List all integrations for the current user."""
    integrations = list_integrations(db, current_user.id)
    return [
        {
            "id": str(i.id),
            "integration_type": i.integration_type,
            "enabled": i.enabled,
            "created_at": i.created_at.isoformat(),
            "updated_at": i.updated_at.isoformat(),
        }
        for i in integrations
    ]


@router.post(
    "", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED
)
def create_integration(
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add a new integration.

    Body: { "integration_type": "wordpress", "config_encrypted": "..." }
    """
    integration_type = payload.get("integration_type", "").strip()
    config_encrypted = payload.get("config_encrypted", "")

    if not integration_type or not config_encrypted:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="integration_type and config_encrypted are required",
        )

    try:
        integration = add_integration(
            db, current_user.id, integration_type, config_encrypted
        )
    except IntegrationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return {
        "id": str(integration.id),
        "integration_type": integration.integration_type,
        "enabled": integration.enabled,
        "created_at": integration.created_at.isoformat(),
    }


@router.get("/{integration_id}", response_model=dict[str, Any])
def get_integration_endpoint(
    integration_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Get a single integration by ID."""
    try:
        integration = get_integration(db, integration_id, current_user.id)
    except IntegrationError as exc:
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
        "id": str(integration.id),
        "integration_type": integration.integration_type,
        "enabled": integration.enabled,
        "created_at": integration.created_at.isoformat(),
        "updated_at": integration.updated_at.isoformat(),
    }


@router.patch("/{integration_id}", response_model=dict[str, Any])
def update_integration_endpoint(
    integration_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Update an integration's config or enabled status."""
    try:
        integration = update_integration(
            db,
            integration_id,
            current_user.id,
            config_encrypted=payload.get("config_encrypted"),
            enabled=payload.get("enabled"),
        )
    except IntegrationError as exc:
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
        "id": str(integration.id),
        "integration_type": integration.integration_type,
        "enabled": integration.enabled,
        "updated_at": integration.updated_at.isoformat(),
    }


@router.patch(
    "/{integration_id}/toggle", response_model=dict[str, Any]
)
def toggle_integration_endpoint(
    integration_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Enable or disable an integration.

    Body: { "enabled": true }
    """
    enabled = payload.get("enabled")
    if enabled is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="enabled is required",
        )

    try:
        integration = toggle_integration(db, integration_id, current_user.id, enabled)
    except IntegrationError as exc:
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
        "id": str(integration.id),
        "enabled": integration.enabled,
    }


@router.delete("/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_integration(
    integration_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete an integration, verifying ownership."""
    try:
        delete_integration(db, integration_id, current_user.id)
    except IntegrationError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
