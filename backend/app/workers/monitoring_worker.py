"""Celery worker tasks for scheduled monitoring.

Tasks are executed by Celery workers scheduled via Celery beat.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from app.core.celery_app import celery_app
from app.core.database import get_session_factory
from app.models.entities import AuditRun, Property, Schedule
from app.services.monitoring.service import create_alert, mark_schedule_ran
from app.workers.audit_runner import enqueue_audit_job


@celery_app.task(name="app.workers.monitoring_worker.run_due_schedules")  # type: ignore[untyped-decorator]
def run_due_schedules() -> dict[str, Any]:
    """Celery beat task: run all due scheduled audits.

    Runs every hour. For each due schedule, creates an audit run, enqueues
    an audit job, and creates an in-app alert notifying the user.
    """
    session_factory = get_session_factory()
    db = session_factory()
    results: dict[str, Any] = {"ran": 0, "errors": []}

    try:
        due = __import__(
            "app.services.monitoring.service", fromlist=["get_due_schedules"]
        ).get_due_schedules(db)
        for schedule in due:
            try:
                prop = db.get(Property, schedule.property_id)
                if prop is None:
                    continue

                # Create an audit run record
                audit = AuditRun(
                    property_id=prop.id,
                    target_url=prop.root_url,
                    audit_scope="full",
                    status="queued",
                    progress_pct=0,
                    current_stage="queued",
                )
                db.add(audit)
                db.commit()
                db.refresh(audit)

                # Enqueue the audit job
                enqueue_audit_job(
                    audit_id=audit.id,
                    max_pages=20,
                    max_depth=2,
                    render_mode="auto",
                    capture_screenshots=False,
                    session_factory=session_factory,
                )

                # Create alert notifying user
                create_alert(
                    db,
                    schedule.user_id,
                    alert_type="scheduled_audit",
                    severity="info",
                    title=f"Scheduled audit started for {prop.name}",
                    message=f"A {schedule.frequency} audit has started for {prop.root_url}.",
                )

                mark_schedule_ran(db, schedule.id)
                results["ran"] += 1
            except Exception as exc:  # noqa: BLE001
                results["errors"].append(
                    {
                        "schedule_id": str(schedule.id),
                        "error": str(exc),
                    }
                )
    finally:
        db.close()

    return results


__all__ = ["run_due_schedules"]
