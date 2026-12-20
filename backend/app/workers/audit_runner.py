"""In-process async background worker for audit runs."""

from __future__ import annotations

import asyncio
import uuid

from sqlalchemy.orm import Session, sessionmaker

from app.core.database import get_session_factory
from app.models.entities import AuditRun
from app.services.audit_pipeline import execute_audit_pipeline

_ACTIVE_TASKS: dict[uuid.UUID, asyncio.Task[None]] = {}


async def _run_audit_job(
    audit_id: uuid.UUID,
    *,
    max_pages: int,
    max_depth: int,
    render_mode: str,
    capture_screenshots: bool,
    session_factory: sessionmaker[Session],
) -> None:
    db = session_factory()
    try:
        audit_run = db.get(AuditRun, audit_id)
        if audit_run is None:
            return
        await execute_audit_pipeline(
            db,
            audit_run,
            max_pages=max_pages,
            max_depth=max_depth,
            render_mode=render_mode,
            capture_screenshots=capture_screenshots,
        )
    finally:
        db.close()
        _ACTIVE_TASKS.pop(audit_id, None)


def enqueue_audit_job(
    audit_id: uuid.UUID,
    *,
    max_pages: int = 20,
    max_depth: int = 3,
    render_mode: str = "auto",
    capture_screenshots: bool = False,
    session_factory: sessionmaker[Session] | None = None,
) -> asyncio.Task[None]:
    """Schedule an audit run on the running event loop."""
    factory = session_factory or get_session_factory()
    task = asyncio.create_task(
        _run_audit_job(
            audit_id,
            max_pages=max_pages,
            max_depth=max_depth,
            render_mode=render_mode,
            capture_screenshots=capture_screenshots,
            session_factory=factory,
        )
    )
    _ACTIVE_TASKS[audit_id] = task
    return task
