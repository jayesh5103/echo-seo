"""Monitoring API endpoints (alerts & schedules).

All endpoints are tenant-scoped: users can only manage their own alerts
and schedules. Alert delivery is in-app only.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import User
from app.services.monitoring import MonitoringError
from app.services.monitoring.service import (
    add_schedule,
    delete_alert,
    delete_schedule,
    get_due_schedules,
    get_unread_count,
    list_alerts,
    list_schedules,
    mark_alert_read,
    mark_all_alerts_read,
    mark_schedule_ran,
    update_schedule,
)

router = APIRouter(prefix="/api/v1/monitoring", tags=["monitoring"])


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------

@router.get("/alerts", response_model=list[dict[str, Any]])
def list_user_alerts(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    unread_only: bool = Query(default=False),
) -> list[dict[str, Any]]:
    """List alerts for the current user."""
    alerts = list_alerts(db, current_user.id, unread_only=unread_only)
    return [
        {
            "id": str(a.id),
            "alert_type": a.alert_type,
            "severity": a.severity,
            "title": a.title,
            "message": a.message,
            "is_read": a.is_read,
            "created_at": a.created_at.isoformat(),
            "read_at": a.read_at.isoformat() if a.read_at else None,
        }
        for a in alerts
    ]


@router.get("/alerts/unread-count", response_model=dict[str, int])
def get_alert_unread_count(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int]:
    """Return the count of unread alerts for the current user."""
    return {"unread_count": get_unread_count(db, current_user.id)}


@router.patch("/alerts/{alert_id}/read", response_model=dict[str, Any])
def mark_alert_as_read(
    alert_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Mark an alert as read."""
    try:
        alert = mark_alert_read(db, alert_id, current_user.id)
    except MonitoringError as exc:
        if exc.args[0] == "Access denied.":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return {"id": str(alert.id), "is_read": alert.is_read}


@router.post("/alerts/mark-all-read", response_model=dict[str, int])
def mark_all_alerts_as_read(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int]:
    """Mark all unread alerts for the current user as read."""
    return {"marked_count": mark_all_alerts_read(db, current_user.id)}


@router.delete("/alerts/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_alert(
    alert_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete an alert, verifying ownership."""
    try:
        delete_alert(db, alert_id, current_user.id)
    except MonitoringError as exc:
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
# Schedules
# ---------------------------------------------------------------------------

@router.get("/schedules", response_model=list[dict[str, Any]])
def list_user_schedules(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """List all schedules for the current user."""
    schedules = list_schedules(db, current_user.id)
    return [
        {
            "id": str(s.id),
            "property_id": str(s.property_id),
            "property_name": s.property.name if s.property else None,
            "frequency": s.frequency,
            "enabled": s.enabled,
            "last_run": s.last_run.isoformat() if s.last_run else None,
            "next_run": s.next_run.isoformat() if s.next_run else None,
            "created_at": s.created_at.isoformat(),
        }
        for s in schedules
    ]


@router.post(
    "/schedules", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED
)
def create_schedule(
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Add a scheduled audit for a property.

    Body: { "property_id": "...", "frequency": "weekly" }
    """
    property_id = payload.get("property_id")
    frequency = payload.get("frequency", "weekly")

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
        schedule = add_schedule(
            db, current_user.id, property_uuid, frequency=frequency
        )
    except MonitoringError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return {
        "id": str(schedule.id),
        "property_id": str(schedule.property_id),
        "frequency": schedule.frequency,
        "enabled": schedule.enabled,
        "next_run": schedule.next_run.isoformat() if schedule.next_run else None,
    }


@router.patch("/schedules/{schedule_id}", response_model=dict[str, Any])
def update_schedule_endpoint(
    schedule_id: UUID,
    payload: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Update a schedule."""
    try:
        schedule = update_schedule(
            db,
            schedule_id,
            current_user.id,
            frequency=payload.get("frequency"),
            enabled=payload.get("enabled"),
        )
    except MonitoringError as exc:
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
        "id": str(schedule.id),
        "frequency": schedule.frequency,
        "enabled": schedule.enabled,
        "next_run": schedule.next_run.isoformat() if schedule.next_run else None,
    }


@router.delete("/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_schedule(
    schedule_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete a schedule, verifying ownership."""
    try:
        delete_schedule(db, schedule_id, current_user.id)
    except MonitoringError as exc:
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
# Due schedules (for Celery beat worker)
# ---------------------------------------------------------------------------

@router.get("/schedules/due", response_model=list[dict[str, Any]])
def get_due_schedules_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """Return schedules that are due to run (internal/Celery use)."""
    schedules = get_due_schedules(db)
    return [
        {
            "id": str(s.id),
            "user_id": str(s.user_id),
            "property_id": str(s.property_id),
            "frequency": s.frequency,
        }
        for s in schedules
    ]


@router.post(
    "/schedules/{schedule_id}/ran", response_model=dict[str, Any]
)
def mark_schedule_as_ran(
    schedule_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Mark a schedule as having just run (internal/Celery use)."""
    try:
        schedule = mark_schedule_ran(db, schedule_id)
    except MonitoringError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return {
        "id": str(schedule.id),
        "last_run": schedule.last_run.isoformat() if schedule.last_run else None,
        "next_run": schedule.next_run.isoformat() if schedule.next_run else None,
    }
