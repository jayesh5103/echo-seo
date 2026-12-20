"""Multi-format audit export endpoints (JSON, Markdown, HTML, XLSX, PDF, ZIP)."""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import AuditRun, FixKitItem, Property, User
from app.services.exports.html_workbench import export_html_workbench
from app.services.exports.markdown_exp import (
    export_action_plan_markdown,
    export_full_audit_markdown,
)
from app.services.exports.pdf_exp import export_audit_pdf
from app.services.exports.xlsx_exp import export_audit_xlsx
from app.services.exports.zip_exp import export_fix_kit_zip

router = APIRouter(prefix="/api/v1/exports", tags=["exports"])


def _get_owned_completed_audit(db: Session, user: User, audit_id: uuid.UUID) -> AuditRun:
    audit = db.scalar(
        select(AuditRun)
        .join(Property, AuditRun.property_id == Property.id)
        .where(AuditRun.id == audit_id, Property.user_id == user.id)
    )
    if audit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit run not found")
    if not audit.audit_envelope_json:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Audit report envelope is not ready yet",
        )
    return audit


@router.get("/audits/{audit_id}/json")
def download_audit_json(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Download validated `audit-data.json`."""
    audit = _get_owned_completed_audit(db, current_user, audit_id)
    payload = json.dumps(audit.audit_envelope_json, indent=2)
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="audit-{audit.id}.json"'},
    )


@router.get("/audits/{audit_id}/markdown")
def download_audit_markdown(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    doc: str = Query(default="full"),
) -> Response:
    """Download `FULL-AUDIT-REPORT.md` or `ACTION-PLAN.md`."""
    audit = _get_owned_completed_audit(db, current_user, audit_id)
    if doc == "action-plan":
        md = export_action_plan_markdown(audit.audit_envelope_json)
        filename = "ACTION-PLAN.md"
    else:
        md = export_full_audit_markdown(audit.audit_envelope_json)
        filename = "FULL-AUDIT-REPORT.md"
    return Response(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/audits/{audit_id}/html")
def download_audit_html_workbench(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Download interactive dark-glass HTML Workbench report."""
    audit = _get_owned_completed_audit(db, current_user, audit_id)
    html_doc = export_html_workbench(audit.audit_envelope_json)
    return Response(
        content=html_doc,
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="workbench-{audit.id}.html"'},
    )


@router.get("/audits/{audit_id}/xlsx")
def download_audit_xlsx(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Download multi-sheet XLSX audit workbook."""
    audit = _get_owned_completed_audit(db, current_user, audit_id)
    xlsx_bytes = export_audit_xlsx(audit.audit_envelope_json)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="echo-audit-{audit.id}.xlsx"'},
    )


@router.get("/audits/{audit_id}/pdf")
async def download_audit_pdf(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Download A4 executive PDF audit report."""
    audit = _get_owned_completed_audit(db, current_user, audit_id)
    pdf_bytes = await export_audit_pdf(audit.audit_envelope_json, use_playwright=False)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="echo-audit-{audit.id}.pdf"'},
    )


@router.get("/audits/{audit_id}/zip")
def download_fix_kit_zip(
    audit_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Download complete Fix Kit + Report ZIP archive."""
    audit = _get_owned_completed_audit(db, current_user, audit_id)
    items = db.scalars(
        select(FixKitItem).where(FixKitItem.audit_run_id == audit.id)
    ).all()
    item_dicts: list[dict[str, Any]] = [
        {"filename": i.filename, "content": i.content} for i in items
    ]
    zip_bytes = export_fix_kit_zip(audit.audit_envelope_json, item_dicts)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="echo-fix-kit-{audit.id}.zip"'},
    )
