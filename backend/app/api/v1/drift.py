"""Drift Baseline capture and 17-Rule Comparison API endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.url_safety import URLSafetyError, validate_url_syntax
from app.models.entities import DriftBaseline, DriftComparison, Property, User
from app.schemas.drift import (
    DriftBaselineCreateRequest,
    DriftBaselineResponse,
    DriftCompareRequest,
    DriftComparisonResponse,
)
from app.services.drift.baseline_service import capture_baseline, compare_against_baseline

router = APIRouter(prefix="/api/v1/drift", tags=["drift"])


def _get_owned_baseline(
    db: Session, user: User, baseline_id: uuid.UUID
) -> DriftBaseline:
    baseline = db.scalar(
        select(DriftBaseline)
        .join(Property, DriftBaseline.property_id == Property.id)
        .where(DriftBaseline.id == baseline_id, Property.user_id == user.id)
    )
    if baseline is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Drift baseline not found",
        )
    return baseline


@router.get("/baselines", response_model=list[DriftBaselineResponse])
def list_baselines(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    property_id: uuid.UUID | None = None,
) -> list[DriftBaselineResponse]:
    """List captured drift baselines owned by the authenticated user."""
    stmt = (
        select(DriftBaseline)
        .join(Property, DriftBaseline.property_id == Property.id)
        .where(Property.user_id == current_user.id)
    )
    if property_id is not None:
        stmt = stmt.where(DriftBaseline.property_id == property_id)
    rows = db.scalars(stmt.order_by(DriftBaseline.captured_at.desc())).all()
    return [DriftBaselineResponse.model_validate(r) for r in rows]


@router.post(
    "/baselines",
    response_model=DriftBaselineResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_baseline(
    payload: DriftBaselineCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DriftBaselineResponse:
    """Capture a new SEO/CWV/WCAG drift baseline snapshot."""
    prop = db.scalar(
        select(Property).where(
            Property.id == payload.property_id,
            Property.user_id == current_user.id,
        )
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found")

    target_url = (payload.url or prop.root_url).strip()
    try:
        validate_url_syntax(target_url)
    except URLSafetyError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    baseline = await capture_baseline(
        db,
        prop,
        url=target_url,
        label=payload.label,
        raw_html=payload.raw_html,
        cwv=payload.cwv,
    )
    return DriftBaselineResponse.model_validate(baseline)


@router.post("/baselines/{baseline_id}/compare", response_model=DriftComparisonResponse)
async def compare_baseline(
    baseline_id: uuid.UUID,
    payload: DriftCompareRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DriftComparisonResponse:
    """Run 17-rule drift comparison against a saved baseline."""
    baseline = _get_owned_baseline(db, current_user, baseline_id)
    comparison = await compare_against_baseline(
        db,
        baseline,
        raw_html=payload.raw_html,
        status_code=payload.status_code,
        cwv=payload.cwv,
        wcag_summary=payload.wcag_summary,
    )
    return DriftComparisonResponse.model_validate(comparison)


@router.get(
    "/baselines/{baseline_id}/comparisons",
    response_model=list[DriftComparisonResponse],
)
def list_comparisons(
    baseline_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DriftComparisonResponse]:
    """List historical drift comparisons for a baseline."""
    baseline = _get_owned_baseline(db, current_user, baseline_id)
    rows = db.scalars(
        select(DriftComparison)
        .where(DriftComparison.baseline_id == baseline.id)
        .order_by(DriftComparison.compared_at.desc())
    ).all()
    return [DriftComparisonResponse.model_validate(r) for r in rows]


@router.delete("/baselines/{baseline_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_baseline(
    baseline_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete an owned drift baseline and its comparison history."""
    baseline = _get_owned_baseline(db, current_user, baseline_id)
    db.delete(baseline)
    db.commit()
