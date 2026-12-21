"""Dashboard KPI and executive report endpoints for EchoSEO."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import AuditFinding, AuditRun, Property, User
from app.services.exports.pdf_exp import export_audit_pdf
from app.services.reports.plain_english import enrich_findings
from app.services.reports.service import build_executive_envelope, get_dashboard_summary

router = APIRouter(prefix="/api/v1", tags=["dashboard", "reports"])


@router.get("/dashboard/summary", response_model=dict[str, Any])
def dashboard_summary(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    property_id: UUID | None = None,
) -> dict[str, Any]:
    """Return KPI dashboard summary for the current user's properties.

    Includes overall health, category scores, issue counts by severity/pillar,
    quick wins, and 30-day health trend.
    """
    return get_dashboard_summary(db, current_user.id, property_id)


@router.get("/dashboard/properties", response_model=list[dict[str, Any]])
def dashboard_properties(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    """Return a lightweight list of properties with latest audit snapshot."""
    summary = get_dashboard_summary(db, current_user.id)
    return cast(list[dict[str, Any]], summary.get("properties", []))


@router.get("/reports/executive/{audit_id}")
def executive_report(
    audit_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    format: str = Query(default="pdf", pattern="^(pdf|html)$"),
) -> Response:
    """Generate an executive summary report for a single audit.

    - `format=pdf`: Returns a downloadable A4 PDF.
    - `format=html`: Returns an HTML document for viewing/printing.
    """
    envelope = build_executive_envelope(db, audit_id, current_user.id)

    if format == "html":
        from app.services.exports.html_workbench import export_html_workbench

        html_doc = export_html_workbench(envelope)
        return Response(
            content=html_doc,
            media_type="text/html",
            headers={
                "Content-Disposition": f'inline; filename="executive-report-{audit_id}.html"'
            },
        )

    pdf_bytes = export_audit_pdf(envelope, use_playwright=True)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="executive-report-{audit_id}.pdf"'
        },
    )


@router.get("/audits/{audit_id}/findings/plain", response_model=list[dict[str, Any]])
def findings_plain_english(
    audit_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    pillar: str | None = None,
    severity: str | None = None,
) -> list[dict[str, Any]]:
    """Return audit findings enriched with plain-English descriptions.

    Each finding includes a `plain_english` block with title, what_it_means,
    why_it_matters, how_to_fix, business_impact, fix_effort, and
    estimated_traffic_impact — written for non-technical audiences.
    """
    # Verify ownership via audit run
    audit = db.get(AuditRun, audit_id)
    if audit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit not found")

    prop = db.get(Property, audit.property_id)
    if prop is None or prop.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    stmt = select(AuditFinding).where(AuditFinding.audit_run_id == audit_id)
    if pillar:
        stmt = stmt.where(AuditFinding.pillar == pillar.upper())
    if severity:
        stmt = stmt.where(AuditFinding.severity == severity.capitalize())

    rows = db.scalars(stmt).all()
    return enrich_findings([r.__dict__ for r in rows])
