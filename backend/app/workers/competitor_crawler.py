"""Celery worker tasks for competitor intelligence.

Tasks are executed by Celery workers scheduled via Celery beat.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.core.celery_app import celery_app
from app.core.database import get_session_factory
from app.models.entities import Competitor
from app.services.competitor.service import crawl_competitor


@celery_app.task(name="app.workers.competitor_crawler.crawl_all_competitors")  # type: ignore[untyped-decorator]
def crawl_all_competitors() -> dict[str, Any]:
    """Celery beat task: crawl all competitors for all users.

    Runs on a weekly schedule. Each competitor gets a fresh snapshot.
    Errors on individual competitors do not stop the whole batch.
    """
    session_factory = get_session_factory()
    db = session_factory()
    results: dict[str, Any] = {"crawled": 0, "errors": []}

    try:
        competitors = db.scalars(select(Competitor)).all()
        for competitor in competitors:
            try:
                crawl_competitor(db, competitor.id)
                results["crawled"] += 1
            except Exception as exc:  # noqa: BLE001 - continue on error
                results["errors"].append(
                    {
                        "competitor_id": str(competitor.id),
                        "domain": competitor.domain,
                        "error": str(exc),
                    }
                )
    finally:
        db.close()

    return results


__all__ = ["crawl_all_competitors"]
