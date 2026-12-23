"""Unit tests for Monitoring service (alerts & schedules)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.database import Base, build_engine
from app.models import Alert, Property, Schedule, User
from app.services.monitoring import MonitoringError
from app.services.monitoring.service import (
    add_schedule,
    create_alert,
    delete_alert,
    delete_schedule,
    get_alert,
    get_due_schedules,
    get_schedule,
    get_unread_count,
    list_alerts,
    list_schedules,
    mark_all_alerts_read,
    mark_alert_read,
    update_schedule,
)


def _memory_session() -> Session:
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def _create_user(db: Session, email: str | None = None) -> User:
    user = User(
        email=email or f"test{uuid4().hex[:8]}@example.com",
        full_name="Test User",
        password_hash="hash",
    )
    db.add(user)
    db.flush()
    return user


def _create_property(db: Session, user_id, root_url="https://example.com") -> Property:
    from urllib.parse import urlparse
    domain = urlparse(root_url).netloc or root_url
    prop = Property(
        user_id=user_id,
        name="Test Store",
        root_url=root_url,
        normalized_domain=domain,
        asset_type="ecommerce",
    )
    db.add(prop)
    db.flush()
    return prop


def test_create_and_list_alerts() -> None:
    """Alerts can be created and listed for a user."""
    with _memory_session() as db:
        user = _create_user(db)

        a1 = create_alert(
            db, user.id, "critical_issue", "critical",
            "Site Down", "Homepage returns 500",
        )
        a2 = create_alert(
            db, user.id, "new_finding", "high",
            "Missing H1", "Product page missing H1 heading",
        )

        alerts = list_alerts(db, user.id)
        assert len(alerts) == 2
        titles = {a.title for a in alerts}
        assert titles == {"Site Down", "Missing H1"}


def test_alert_unread_count() -> None:
    """Unread alert count is correct."""
    with _memory_session() as db:
        user = _create_user(db)

        a1 = create_alert(db, user.id, "critical_issue", "critical", "A", "B")
        create_alert(db, user.id, "new_finding", "high", "C", "D")

        assert get_unread_count(db, user.id) == 2

        mark_alert_read(db, a1.id, user.id)
        assert get_unread_count(db, user.id) == 1


def test_mark_alert_read() -> None:
    """Alerts can be marked as read."""
    with _memory_session() as db:
        user = _create_user(db)
        alert = create_alert(db, user.id, "critical_issue", "critical", "A", "B")

        assert not alert.is_read
        updated = mark_alert_read(db, alert.id, user.id)
        assert updated.is_read is True
        assert updated.read_at is not None


def test_mark_all_alerts_read() -> None:
    """All alerts can be marked as read."""
    with _memory_session() as db:
        user = _create_user(db)

        create_alert(db, user.id, "critical_issue", "critical", "A", "B")
        create_alert(db, user.id, "new_finding", "high", "C", "D")

        assert get_unread_count(db, user.id) == 2
        count = mark_all_alerts_read(db, user.id)
        assert count == 2
        assert get_unread_count(db, user.id) == 0


def test_get_alert_verifies_ownership() -> None:
    """get_alert raises MonitoringError for wrong user."""
    with _memory_session() as db:
        user1 = _create_user(db)
        user2 = _create_user(db)
        alert = create_alert(db, user1.id, "critical_issue", "critical", "A", "B")

        assert get_alert(db, alert.id, user1.id) == alert

        with pytest.raises(MonitoringError, match="Access denied"):
            get_alert(db, alert.id, user2.id)


def test_delete_alert() -> None:
    """Alerts can be deleted."""
    with _memory_session() as db:
        user = _create_user(db)
        alert = create_alert(db, user.id, "critical_issue", "critical", "A", "B")

        delete_alert(db, alert.id, user.id)
        alerts = list_alerts(db, user.id)
        assert len(alerts) == 0


def test_add_and_list_schedules() -> None:
    """Schedules can be added and listed for a user."""
    with _memory_session() as db:
        user = _create_user(db)
        prop1 = _create_property(db, user.id, "https://store1.com")
        prop2 = _create_property(db, user.id, "https://store2.com")

        s1 = add_schedule(db, user.id, prop1.id, "weekly")
        s2 = add_schedule(db, user.id, prop2.id, "monthly")

        schedules = list_schedules(db, user.id)
        assert len(schedules) == 2
        frequencies = {s.frequency for s in schedules}
        assert frequencies == {"weekly", "monthly"}


def test_get_schedule_verifies_ownership() -> None:
    """get_schedule raises MonitoringError for wrong user."""
    with _memory_session() as db:
        user1 = _create_user(db)
        user2 = _create_user(db)
        prop = _create_property(db, user1.id)
        schedule = add_schedule(db, user1.id, prop.id, "weekly")

        assert get_schedule(db, schedule.id, user1.id) == schedule

        with pytest.raises(MonitoringError, match="Access denied"):
            get_schedule(db, schedule.id, user2.id)


def test_delete_schedule() -> None:
    """Schedules can be deleted."""
    with _memory_session() as db:
        user = _create_user(db)
        prop = _create_property(db, user.id)
        schedule = add_schedule(db, user.id, prop.id, "weekly")

        delete_schedule(db, schedule.id, user.id)
        schedules = list_schedules(db, user.id)
        assert len(schedules) == 0


def test_update_schedule() -> None:
    """Schedules can be updated."""
    with _memory_session() as db:
        user = _create_user(db)
        prop = _create_property(db, user.id)
        schedule = add_schedule(db, user.id, prop.id, "weekly")

        updated = update_schedule(
            db, schedule.id, user.id, frequency="monthly", enabled=False
        )
        assert updated.frequency == "monthly"
        assert updated.enabled is False


def test_get_due_schedules() -> None:
    """Due schedules are returned correctly."""
    with _memory_session() as db:
        user = _create_user(db)
        prop1 = _create_property(db, user.id, "https://store1.com")
        prop2 = _create_property(db, user.id, "https://store2.com")

        # Past due schedule
        past = datetime.now(UTC) - timedelta(hours=1)
        past_schedule = Schedule(
            user_id=user.id,
            property_id=prop1.id,
            frequency="weekly",
            enabled=True,
            next_run=past,
        )
        db.add(past_schedule)

        # Future schedule
        future = datetime.now(UTC) + timedelta(days=7)
        future_schedule = Schedule(
            user_id=user.id,
            property_id=prop2.id,
            frequency="monthly",
            enabled=True,
            next_run=future,
        )
        db.add(future_schedule)
        db.commit()

        due = get_due_schedules(db)
        assert len(due) == 1
        assert due[0].id == past_schedule.id
