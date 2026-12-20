"""Blog & Content Intelligence Studio API endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import (
    AuditRun,
    ContentCluster,
    ContentDraft,
    CrawledPage,
    GscMetricDaily,
    Property,
    User,
)
from app.schemas.blog import (
    BriefGenerateRequest,
    ClusterCreateRequest,
    ClusterResponse,
    DraftAnalyzeRequest,
    DraftCreateRequest,
    DraftResponse,
    DraftUpdateRequest,
    HumanizeRequest,
)
from app.services.blog.clusterer import build_keyword_cluster, generate_content_brief
from app.services.blog.eeat_scorer import evaluate_draft
from app.services.blog.humanizer import humanize_draft

router = APIRouter(prefix="/api/v1/blog", tags=["blog"])


def _get_owned_property(db: Session, user: User, property_id: uuid.UUID) -> Property:
    prop = db.scalar(
        select(Property).where(Property.id == property_id, Property.user_id == user.id)
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found")
    return prop


def _get_owned_draft(db: Session, user: User, draft_id: uuid.UUID) -> ContentDraft:
    draft = db.scalar(
        select(ContentDraft)
        .join(Property, ContentDraft.property_id == Property.id)
        .where(ContentDraft.id == draft_id, Property.user_id == user.id)
    )
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    return draft


@router.get("/clusters", response_model=list[ClusterResponse])
def list_clusters(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    property_id: uuid.UUID | None = None,
) -> list[ClusterResponse]:
    """List saved keyword clusters for the authenticated user."""
    stmt = (
        select(ContentCluster)
        .join(Property, ContentCluster.property_id == Property.id)
        .where(Property.user_id == current_user.id)
    )
    if property_id is not None:
        stmt = stmt.where(ContentCluster.property_id == property_id)
    rows = db.scalars(stmt.order_by(ContentCluster.created_at.desc())).all()
    return [ClusterResponse.model_validate(r) for r in rows]


@router.post("/clusters", response_model=ClusterResponse, status_code=status.HTTP_201_CREATED)
def create_cluster(
    payload: ClusterCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ClusterResponse:
    """Generate and save a semantic keyword cluster grounded in GSC + crawled pages."""
    prop = _get_owned_property(db, current_user, payload.property_id)

    gsc_rows = db.scalars(
        select(GscMetricDaily)
        .where(GscMetricDaily.property_id == prop.id, GscMetricDaily.query_text != "")
        .order_by(GscMetricDaily.impressions.desc())
        .limit(100)
    ).all()
    gsc_queries = [
        {"query_text": g.query_text, "impressions": g.impressions, "position": g.position}
        for g in gsc_rows
    ]

    latest_audit = db.scalar(
        select(AuditRun)
        .where(AuditRun.property_id == prop.id, AuditRun.status == "completed")
        .order_by(AuditRun.completed_at.desc())
        .limit(1)
    )
    existing_pages: list[dict[str, Any]] = []
    if latest_audit is not None:
        pages = db.scalars(
            select(CrawledPage).where(CrawledPage.audit_run_id == latest_audit.id)
        ).all()
        existing_pages = [{"url": p.url, "title": p.title} for p in pages]

    cluster_map = build_keyword_cluster(
        seed_keyword=payload.seed_keyword,
        gsc_queries=gsc_queries,
        existing_pages=existing_pages,
    )
    cluster = ContentCluster(
        property_id=prop.id,
        seed_keyword=payload.seed_keyword.strip(),
        pillar_title=str(cluster_map["pillar_title"]),
        cluster_map_json=cluster_map,
    )
    db.add(cluster)
    db.commit()
    db.refresh(cluster)
    return ClusterResponse.model_validate(cluster)


@router.post("/brief")
def create_brief(
    payload: BriefGenerateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Generate a structured AEO/SEO content brief with internal link targets."""
    prop = _get_owned_property(db, current_user, payload.property_id)
    latest_audit = db.scalar(
        select(AuditRun)
        .where(AuditRun.property_id == prop.id, AuditRun.status == "completed")
        .order_by(AuditRun.completed_at.desc())
        .limit(1)
    )
    link_targets: list[str] = []
    if latest_audit is not None:
        pages = db.scalars(
            select(CrawledPage).where(CrawledPage.audit_run_id == latest_audit.id).limit(10)
        ).all()
        link_targets = [p.url for p in pages]

    return generate_content_brief(
        target_keyword=payload.target_keyword,
        title=payload.title,
        internal_link_targets=link_targets,
        author_name=payload.author_name,
    )


@router.get("/drafts", response_model=list[DraftResponse])
def list_drafts(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    property_id: uuid.UUID | None = None,
) -> list[DraftResponse]:
    """List blog drafts for the authenticated user."""
    stmt = (
        select(ContentDraft)
        .join(Property, ContentDraft.property_id == Property.id)
        .where(Property.user_id == current_user.id)
    )
    if property_id is not None:
        stmt = stmt.where(ContentDraft.property_id == property_id)
    rows = db.scalars(stmt.order_by(ContentDraft.updated_at.desc())).all()
    return [DraftResponse.model_validate(r) for r in rows]


@router.post("/drafts", response_model=DraftResponse, status_code=status.HTTP_201_CREATED)
def create_draft(
    payload: DraftCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DraftResponse:
    """Create and score a blog draft."""
    prop = _get_owned_property(db, current_user, payload.property_id)
    eval_res = evaluate_draft(
        title=payload.title,
        markdown_body=payload.markdown_body,
        meta_description=payload.meta_description,
        author_name=payload.author_name,
        target_keyword=payload.target_keyword,
        target_url=payload.target_url,
    )
    draft = ContentDraft(
        property_id=prop.id,
        cluster_id=payload.cluster_id,
        title=payload.title.strip(),
        target_keyword=payload.target_keyword,
        target_url=payload.target_url,
        markdown_body=payload.markdown_body,
        eeat_score=eval_res["eeat_score"],
        aeo_readiness_score=eval_res["aeo_readiness_score"],
        pre_publish_checks_json=eval_res,
        status="ready" if eval_res["ready_to_publish"] else "draft",
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return DraftResponse.model_validate(draft)


@router.patch("/drafts/{draft_id}", response_model=DraftResponse)
def update_draft(
    draft_id: uuid.UUID,
    payload: DraftUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DraftResponse:
    """Update a draft and recompute E-E-A-T, AEO, and pre-publish checks."""
    draft = _get_owned_draft(db, current_user, draft_id)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(draft, k, v)

    eval_res = evaluate_draft(
        title=draft.title,
        markdown_body=draft.markdown_body,
        target_keyword=draft.target_keyword,
        target_url=draft.target_url,
    )
    draft.eeat_score = eval_res["eeat_score"]
    draft.aeo_readiness_score = eval_res["aeo_readiness_score"]
    draft.pre_publish_checks_json = eval_res
    db.commit()
    db.refresh(draft)
    return DraftResponse.model_validate(draft)


@router.delete("/drafts/{draft_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_draft(
    draft_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete a blog draft."""
    draft = _get_owned_draft(db, current_user, draft_id)
    db.delete(draft)
    db.commit()


@router.post("/analyze")
def analyze_draft_inline(
    payload: DraftAnalyzeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, Any]:
    """Run E-E-A-T, AEO, readability & pre-publish gate on pasted Markdown."""
    return evaluate_draft(
        title=payload.title,
        markdown_body=payload.markdown_body,
        meta_description=payload.meta_description,
        author_name=payload.author_name,
        target_keyword=payload.target_keyword,
        target_url=payload.target_url,
    )


@router.post("/humanize")
def humanize_text_inline(
    payload: HumanizeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, Any]:
    """Deterministically strip invisible Unicode watermarks and conservative AI clichés."""
    res = humanize_draft(payload.text, apply_cliche_swaps=payload.apply_cliche_swaps)
    return {
        "cleaned_text": res.cleaned_text,
        "watermarks_removed": res.watermarks_removed,
        "cliches_replaced": res.cliches_replaced,
        "changes": res.changes,
    }
