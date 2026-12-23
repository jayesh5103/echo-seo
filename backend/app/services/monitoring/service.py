"""Service layer for Scheduled Monitoring & Alerts.

Handles alert creation/listing/marking-as-read and schedule management
for automated recurring audits.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import Alert, Property, Schedule


class MonitoringError(Exception):
    """Raised when a monitoring operation fails."""


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------

def create_alert(
    db: Session,
    user_id: UUID,
    alert_type: str,
    severity: str,
    title: str,
    message: str,
) -> Alert:
    """Create a new in-app alert for a user."""
    alert = Alert(
        user_id=user_id,
        alert_type=alert_type,
        severity=severity,
        title=title,
        message=message,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def list_alerts(
    db: Session,
    user_id: UUID,
    unread_only: bool = False,
) -> list[Alert]:
    """List alerts for a user, optionally filtered to unread only."""
    stmt = (
        select(Alert)
        .where(Alert.user_id == user_id)
        .order_by(Alert.created_at.desc())
    )
    if unread_only:
        stmt = stmt.where(Alert.is_read == False)  # noqa: E712
    return list(db.scalars(stmt).all())


def get_alert(db: Session, alert_id: UUID, user_id: UUID) -> Alert:
    """Get a single alert by ID, verifying ownership."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise MonitoringError("Alert not found.")
    if alert.user_id != user_id:
        raise MonitoringError("Access denied.")
    return alert


def mark_alert_read(db: Session, alert_id: UUID, user_id: UUID) -> Alert:
    """Mark an alert as read."""
    alert = get_alert(db, alert_id, user_id)
    if not alert.is_read:
        alert.is_read = True
        alert.read_at = datetime.now(UTC)
        db.commit()
        db.refresh(alert)
    return alert


def mark_all_alerts_read(db: Session, user_id: UUID) -> int:
    """Mark all unread alerts for a user as read. Returns count marked."""
    stmt = select(Alert).where(
        Alert.user_id == user_id,
        Alert.is_read == False,  # noqa: E712
    )
    alerts = db.scalars(stmt).all()
    now = datetime.now(UTC)
    for alert in alerts:
        alert.is_read = True
        alert.read_at = now
    db.commit()
    return len(alerts)


def get_unread_count(db: Session, user_id: UUID) -> int:
    """Return the count of unread alerts for a user."""
    stmt = select(Alert).where(
        Alert.user_id == user_id,
        Alert.is_read == False,  # noqa: E712
    )
    return len(db.scalars(stmt).all())


def delete_alert(db: Session, alert_id: UUID, user_id: UUID) -> None:
    """Delete an alert, verifying ownership."""
    alert = get_alert(db, alert_id, user_id)
    db.delete(alert)
    db.commit()


# ---------------------------------------------------------------------------
# Schedules
# ---------------------------------------------------------------------------

def add_schedule(
    db: Session,
    user_id: UUID,
    property_id: UUID,
    frequency: str = "weekly",
) -> Schedule:
    """Add a scheduled audit for a property."""
    prop = db.get(Property, property_id)
    if prop is None or prop.user_id != user_id:
        raise MonitoringError("Property not found or access denied.")

    if frequency not in ("weekly", "monthly"):
        raise MonitoringError("Frequency must be 'weekly' or 'monthly'.")

    existing = db.scalar(
        select(Schedule).where(
            Schedule.user_id == user_id,
            Schedule.property_id == property_id,
        )
    )
    if existing is not None:
        existing.frequency = frequency
        existing.enabled = True
        existing.next_run = _compute_next_run(frequency)
        db.commit()
        db.refresh(existing)
        return existing

    schedule = Schedule(
        user_id=user_id,
        property_id=property_id,
        frequency=frequency,
        next_run=_compute_next_run(frequency),
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


def list_schedules(db: Session, user_id: UUID) -> list[Schedule]:
    """List all schedules for a user."""
    stmt = (
        select(Schedule)
        .where(Schedule.user_id == user_id)
        .options(selectinload(Schedule.property))
        .order_by(Schedule.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_schedule(db: Session, schedule_id: UUID, user_id: UUID) -> Schedule:
    """Get a single schedule by ID, verifying ownership."""
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise MonitoringError("Schedule not found.")
    if schedule.user_id != user_id:
        raise MonitoringError("Access denied.")
    return schedule


def update_schedule(
    db: Session,
    schedule_id: UUID,
    user_id: UUID,
    frequency: str | None = None,
    enabled: bool | None = None,
) -> Schedule:
    """Update a schedule's frequency or enabled status."""
    schedule = get_schedule(db, schedule_id, user_id)
    if frequency is not None:
        if frequency not in ("weekly", "monthly"):
            raise MonitoringError("Frequency must be 'weekly' or 'monthly'.")
        schedule.frequency = frequency
        schedule.next_run = _compute_next_run(frequency)
    if enabled is not None:
        schedule.enabled = enabled
    db.commit()
    db.refresh(schedule)
    return schedule


def delete_schedule(db: Session, schedule_id: UUID, user_id: UUID) -> None:
    """Delete a schedule, verifying ownership."""
    schedule = get_schedule(db, schedule_id, user_id)
    db.delete(schedule)
    db.commit()


def get_due_schedules(db: Session) -> list[Schedule]:
    """Return schedules whose next_run is in the past and are enabled."""
    now = datetime.now(UTC)
    stmt = select(Schedule).where(
        Schedule.enabled == True,  # noqa: E712
        Schedule.next_run.is_not(None),
        Schedule.next_run <= now,
    )
    return list(db.scalars(stmt).all())


def mark_schedule_ran(db: Session, schedule_id: UUID) -> Schedule:
    """Update a schedule's last_run and next_run after execution."""
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise MonitoringError("Schedule not found.")
    now = datetime.now(UTC)
    schedule.last_run = now
    schedule.next_run = _compute_next_run(schedule.frequency, now)
    db.commit()
    db.refresh(schedule)
    return schedule


def _compute_next_run(frequency: str, from_time: datetime | None = None) -> datetime:
    """Compute the next run time for a schedule."""
    base = from_time or datetime.now(UTC)
    if frequency == "weekly":
        return base + timedelta(weeks=1)
    return base + timedelta(weeks=4)  # monthly ≈ 4 weeks


__all__ = [
    "MonitoringError",
    "create_alert",
    "list_alerts",
    "get_alert",
    "mark_alert_read",
    "mark_all_alerts_read",
    "get_unread_count",
    "delete_alert",
    "add_schedule",
    "list_schedules",
    "get_schedule",
    "update_schedule",
    "delete_schedule",
    "get_due_schedules",
    "mark_schedule_ran",
]
