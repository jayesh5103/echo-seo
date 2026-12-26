"""Audit launch, retrieval, findings, pages, Fix Kit, and SSE progress endpoints."""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.api.deps import get_current_user, get_current_user_optional
from app.core.database import get_db, get_session_factory
from app.core.url_safety import URLSafetyError, validate_url_syntax
from app.models.entities import AuditFinding, AuditRun, CrawledPage, FixKitItem, Property, User
from app.schemas.audit import (
    AuditCreateRequest,
    AuditFindingResolveRequest,
    AuditFindingResponse,
    AuditRunDetailResponse,
    AuditRunSummaryResponse,
    CrawledPageResponse,
    FixKitItemResponse,
)
from app.workers.audit_runner import enqueue_audit_job

router = APIRouter(prefix="/api/v1/audits", tags=["audits"])

_TERMINAL_STATUSES = frozenset({"completed", "failed", "blocked_by_waf", "partial"})


def _get_owned_audit(db: Session, user: User, audit_id: uuid.UUID) -> AuditRun:
    audit = db.scalar(
        select(AuditRun)
        .join(Property, AuditRun.property_id == Property.id)
        .where(AuditRun.id == audit_id, Property.user_id == user.id)
    )
    if audit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit run not found",
        )
    return audit


@router.get("", response_model=list[AuditRunSummaryResponse])
def list_audits(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    property_id: uuid.UUID | None = None,
) -> list[AuditRunSummaryResponse]:
    """List audit runs belonging to the authenticated user's properties."""
    stmt = (
        select(AuditRun)
        .join(Property, AuditRun.property_id == Property.id)
        .where(Property.user_id == current_user.id)
    )
    if property_id is not None:
        stmt = stmt.where(AuditRun.property_id == property_id)
    stmt = stmt.order_by(AuditRun.created_at.desc())
    rows = db.scalars(stmt).all()
    return [AuditRunSummaryResponse.model_validate(r) for r in rows]


@router.post("", response_model=AuditRunSummaryResponse, status_code=status.HTTP_202_ACCEPTED)
async def launch_audit(
    payload: AuditCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AuditRunSummaryResponse:
    """Create and enqueue a new 4-pillar audit run."""
    prop = db.scalar(
        select(Property).where(
            Property.id == payload.property_id,
            Property.user_id == current_user.id,
        )
    )
    if prop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    target_url = (payload.target_url or prop.root_url).strip()
    try:
        validate_url_syntax(target_url)
    except URLSafetyError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    audit = AuditRun(
        property_id=prop.id,
        target_url=target_url,
        audit_scope=payload.audit_scope,
        status="queued",
        progress_pct=0,
        current_stage="queued",
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)

    enqueue_audit_job(
        audit.id,
        max_pages=payload.max_pages,
        max_depth=payload.max_depth,
        render_mode=payload.render_mode,
        capture_screenshots=payload.capture_screenshots,
    )
    return AuditRunSummaryResponse.model_validate(audit)


@router.get("/{audit_id}", response_model=AuditRunDetailResponse)
def get_audit(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AuditRunDetailResponse:
    """Get full details and validated envelope for a single audit run."""
    audit = _get_owned_audit(db, current_user, audit_id)
    return AuditRunDetailResponse.model_validate(audit)


@router.get("/{audit_id}/findings", response_model=list[AuditFindingResponse])
def list_audit_findings(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    pillar: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    wcag_level: str | None = Query(default=None),
    is_resolved: bool | None = Query(default=None),
) -> list[AuditFindingResponse]:
    """List findings for an audit run with optional pillar/severity/WCAG filters."""
    audit = _get_owned_audit(db, current_user, audit_id)
    stmt = select(AuditFinding).where(AuditFinding.audit_run_id == audit.id)
    if pillar:
        stmt = stmt.where(AuditFinding.pillar == pillar.upper())
    if severity:
        stmt = stmt.where(AuditFinding.severity == severity.capitalize())
    if wcag_level:
        stmt = stmt.where(AuditFinding.wcag_level == wcag_level.upper())
    if is_resolved is not None:
        stmt = stmt.where(AuditFinding.is_resolved == is_resolved)
    rows = db.scalars(stmt).all()
    return [AuditFindingResponse.model_validate(r) for r in rows]


@router.patch("/{audit_id}/findings/{finding_id}", response_model=AuditFindingResponse)
def update_finding_status(
    audit_id: uuid.UUID,
    finding_id: uuid.UUID,
    payload: AuditFindingResolveRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AuditFindingResponse:
    """Mark an audit finding as resolved or unresolved."""
    audit = _get_owned_audit(db, current_user, audit_id)
    finding = db.scalar(
        select(AuditFinding).where(
            AuditFinding.id == finding_id,
            AuditFinding.audit_run_id == audit.id,
        )
    )
    if finding is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit finding not found",
        )
    finding.is_resolved = payload.is_resolved
    db.commit()
    db.refresh(finding)
    return AuditFindingResponse.model_validate(finding)


@router.get("/{audit_id}/pages", response_model=list[CrawledPageResponse])
def list_crawled_pages(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CrawledPageResponse]:
    """List crawled pages and their 4-pillar metrics for an audit run."""
    audit = _get_owned_audit(db, current_user, audit_id)
    rows = db.scalars(
        select(CrawledPage)
        .where(CrawledPage.audit_run_id == audit.id)
        .order_by(CrawledPage.depth.asc())
    ).all()
    return [CrawledPageResponse.model_validate(r) for r in rows]


@router.get("/{audit_id}/pages/{page_id}", response_model=CrawledPageResponse)
def get_crawled_page(
    audit_id: uuid.UUID,
    page_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CrawledPageResponse:
    """Get deep-dive metrics for a single crawled page."""
    audit = _get_owned_audit(db, current_user, audit_id)
    row = db.scalar(
        select(CrawledPage).where(
            CrawledPage.id == page_id,
            CrawledPage.audit_run_id == audit.id,
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crawled page not found",
        )
    return CrawledPageResponse.model_validate(row)


@router.get("/{audit_id}/fix-kit", response_model=list[FixKitItemResponse])
def get_fix_kit(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[FixKitItemResponse]:
    """Return generated ready-to-paste Fix Kit items for an audit run."""
    audit = _get_owned_audit(db, current_user, audit_id)
    rows = db.scalars(
        select(FixKitItem)
        .where(FixKitItem.audit_run_id == audit.id)
        .order_by(FixKitItem.filename.asc())
    ).all()
    return [FixKitItemResponse.model_validate(r) for r in rows]


@router.get("/{audit_id}/stream")
async def stream_audit_progress(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> StreamingResponse:
    """Stream real-time Server-Sent Events (SSE) for audit stage progress."""
    _get_owned_audit(db, current_user, audit_id)
    session_factory = get_session_factory()

    async def event_generator() -> AsyncGenerator[str, None]:
        last_signature: tuple[str, int, str | None] | None = None
        for _ in range(120):
            poll_db = session_factory()
            try:
                run = poll_db.get(AuditRun, audit_id)
                if run is None:
                    yield "event: error\ndata: {\"detail\": \"Audit run not found\"}\n\n"
                    return
                sig = (run.status, run.progress_pct, run.current_stage)
                if sig != last_signature:
                    last_signature = sig
                    payload = json.dumps(
                        {
                            "audit_id": str(run.id),
                            "status": run.status,
                            "progress_pct": run.progress_pct,
                            "current_stage": run.current_stage,
                            "health_score": run.health_score,
                            "pages_crawled": run.pages_crawled,
                            "error_message": run.error_message,
                        }
                    )
                    yield f"event: progress\ndata: {payload}\n\n"
                if run.status in _TERMINAL_STATUSES:
                    return
            finally:
                poll_db.close()
            await asyncio.sleep(0.25)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ---------------------------------------------------------------------------
# Free audit endpoint (no auth required, rate-limited by IP)
# ---------------------------------------------------------------------------

_FREE_AUDIT_LIMIT = 3
_FREE_TRIAL_DAYS = 90

# In-memory store for rate limiting (production would use Redis)
_free_audit_tracker: dict[str, dict[str, Any]] = {}


def _get_client_ip(request: Request) -> str:
    """Extract client IP from request headers."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _is_rate_limited(client_ip: str) -> tuple[bool, dict[str, Any]]:
    """Check if IP has exceeded free audit limit."""
    now = datetime.now(UTC)
    record = _free_audit_tracker.get(client_ip)

    if record is None:
        expires_at = now + timedelta(days=_FREE_TRIAL_DAYS)
        return False, {"count": 0, "first_audit": now, "expires_at": expires_at}

    # Check if trial period has expired
    if now > record["expires_at"]:
        # Reset the trial
        expires_at = now + timedelta(days=_FREE_TRIAL_DAYS)
        _free_audit_tracker[client_ip] = {
            "count": 0,
            "first_audit": now,
            "expires_at": expires_at,
        }
        return False, {"count": 0, "first_audit": now, "expires_at": expires_at}

    if record["count"] >= _FREE_AUDIT_LIMIT:
        return True, record

    return False, record


def _record_free_audit(client_ip: str) -> None:
    """Record a free audit usage."""
    now = datetime.now(UTC)
    record = _free_audit_tracker.get(client_ip)

    if record is None:
        _free_audit_tracker[client_ip] = {
            "count": 1,
            "first_audit": now,
            "expires_at": now + timedelta(days=_FREE_TRIAL_DAYS),
        }
    else:
        record["count"] += 1


@router.post("/free", response_model=dict)
async def launch_free_audit(
    request: Request,
    payload: dict[str, Any],
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_current_user_optional)],
) -> dict[str, Any]:
    """Launch a free audit (rate-limited by IP, 3 audits per 3 months)."""
    target_url = str(payload.get("target_url", "")).strip()
    if not target_url:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="target_url is required",
        )

    try:
        validate_url_syntax(target_url)
    except URLSafetyError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    # Rate limit check
    client_ip = _get_client_ip(request)
    is_limited, record = _is_rate_limited(client_ip)
    if is_limited:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Free trial limit reached ({_FREE_AUDIT_LIMIT} audits per 3 months). "
                   f"First audit: {record['first_audit'].strftime('%Y-%m-%d')}, "
                   f"Expires: {record['expires_at'].strftime('%Y-%m-%d')}.",
        )

    # Create audit run (user may be None for free trial)
    audit = AuditRun(
        property_id=None,
        target_url=target_url,
        audit_scope="full",
        status="queued",
        progress_pct=0,
        current_stage="queued",
        user_id=current_user.id if current_user else None,
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)

    # Record the audit usage
    _record_free_audit(client_ip)

    # Enqueue the audit job
    enqueue_audit_job(
        audit.id,
        max_pages=20,
        max_depth=3,
        render_mode="auto",
        capture_screenshots=False,
    )

    return {
        "audit_id": str(audit.id),
        "is_free": current_user is None,
        "remaining_audits": max(0, _FREE_AUDIT_LIMIT - record["count"] - 1),
    }
