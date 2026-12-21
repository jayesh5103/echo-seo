"""Reports service: dashboard KPI aggregation and executive report generation.

Provides human-readable, small-business-friendly summaries of audit data
plus executive PDF/HTML report generation.
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import AuditFinding, AuditRun, Property
from app.services.reports.plain_english import enrich_findings


def _counts_by_severity(findings: list[AuditFinding]) -> dict[str, int]:
    """Count findings by severity (Critical, High, Medium, Low, Info)."""
    counts = Counter(f.severity for f in findings)
    return {
        "critical": counts.get("Critical", 0),
        "high": counts.get("High", 0),
        "medium": counts.get("Medium", 0),
        "low": counts.get("Low", 0),
        "info": counts.get("Info", 0),
    }


def _counts_by_pillar(findings: list[AuditFinding]) -> dict[str, int]:
    """Count findings by pillar (SEO, AEO, GEO, WCAG)."""
    counts = Counter(f.pillar for f in findings)
    return {
        "seo": counts.get("SEO", 0),
        "aeo": counts.get("AEO", 0),
        "geo": counts.get("GEO", 0),
        "wcag": counts.get("WCAG", 0),
    }


def _quick_wins(findings: list[AuditFinding]) -> list[dict[str, Any]]:
    """Select top quick wins: low effort, high impact issues.

    Sort by severity (Critical/High first), then prefer Low effort.
    Returns up to 5 items with plain-English enrichment.
    """
    severity_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Info": 4}
    effort_order = {"Low": 0, "Medium": 1, "High": 2}

    sorted_findings = sorted(
        findings,
        key=lambda f: (
            severity_order.get(f.severity, 99),
            effort_order.get(f.effort, 99),
        ),
    )

    enriched = enrich_findings([f.__dict__ for f in sorted_findings[:5]])
    return enriched


def get_dashboard_summary(
    db: Session,
    user_id: UUID,
    property_id: UUID | None = None,
) -> dict[str, Any]:
    """Aggregate dashboard KPIs for a user's properties.

    Returns:
        - properties: list of properties with latest audit snapshot
        - overall_health: average health score across properties
        - total_issues: total unresolved findings
        - severity_counts: counts by severity
        - pillar_counts: counts by pillar
        - quick_wins: top 5 low-effort high-impact fixes
        - trend: last 30 days of health scores
        - category_scores: latest 4-pillar scores
    """
    stmt = select(Property).where(Property.user_id == user_id)
    if property_id is not None:
        stmt = stmt.where(Property.id == property_id)
    properties = db.scalars(stmt.options(selectinload(Property.audit_runs))).all()

    property_summaries: list[dict[str, Any]] = []
    all_findings: list[AuditFinding] = []
    all_health_scores: list[float] = []
    latest_audit: AuditRun | None = None

    for prop in properties:
        runs = sorted(prop.audit_runs, key=lambda r: r.created_at, reverse=True)
        latest = runs[0] if runs else None
        if latest:
            all_health_scores.append(latest.health_score or 0)
            if latest_audit is None or (
                latest.created_at
                and latest_audit.created_at
                and latest.created_at > latest_audit.created_at
            ):
                latest_audit = latest
            # Load findings for the latest audit
            findings_stmt = select(AuditFinding).where(
                AuditFinding.audit_run_id == latest.id
            )
            findings = db.scalars(findings_stmt).all()
            all_findings.extend(findings)

        property_summaries.append(
            {
                "id": str(prop.id),
                "name": prop.name,
                "root_url": prop.root_url,
                "asset_type": prop.asset_type,
                "latest_health_score": latest.health_score if latest else None,
                "latest_seo_score": latest.seo_score if latest else None,
                "latest_aeo_score": latest.aeo_score if latest else None,
                "latest_geo_score": latest.geo_score if latest else None,
                "latest_wcag_score": latest.wcag_score if latest else None,
                "latest_status": latest.status if latest else None,
                "pages_crawled": latest.pages_crawled if latest else 0,
                "last_audited_at": latest.created_at.isoformat()
                if latest and latest.created_at
                else None,
                "target_url": latest.target_url if latest else None,
            }
        )

    overall_health = (
        round(sum(all_health_scores) / len(all_health_scores), 1) if all_health_scores else None
    )

    severity_counts = _counts_by_severity(all_findings)
    pillar_counts = _counts_by_pillar(all_findings)
    total_issues = sum(severity_counts.values())
    quick_wins = _quick_wins(all_findings)

    # Trend: last 30 days, daily health scores
    thirty_days_ago = datetime.now(UTC) - timedelta(days=30)
    trend_stmt = (
        select(AuditRun.created_at, AuditRun.health_score)
        .join(Property, AuditRun.property_id == Property.id)
        .where(
            Property.user_id == user_id,
            AuditRun.status == "completed",
            AuditRun.created_at >= thirty_days_ago,
            AuditRun.health_score.is_not(None),
        )
        .order_by(AuditRun.created_at.asc())
    )
    if property_id is not None:
        trend_stmt = trend_stmt.where(Property.id == property_id)

    trend_rows = db.execute(trend_stmt).all()
    trend = [
        {"date": row[0].date().isoformat(), "score": row[1]}
        for row in trend_rows
    ]

    # Latest 4-pillar category scores (from most recent completed audit)
    category_scores: dict[str, float | None] = {
        "seo": None,
        "aeo": None,
        "geo": None,
        "wcag": None,
    }
    if latest_audit:
        category_scores = {
            "seo": latest_audit.seo_score,
            "aeo": latest_audit.aeo_score,
            "geo": latest_audit.geo_score,
            "wcag": latest_audit.wcag_score,
        }

    return {
        "properties": property_summaries,
        "overall_health": overall_health,
        "total_issues": total_issues,
        "severity_counts": severity_counts,
        "pillar_counts": pillar_counts,
        "quick_wins": quick_wins,
        "trend": trend,
        "category_scores": category_scores,
        "generated_at": datetime.now(UTC).isoformat(),
    }


def build_executive_envelope(
    db: Session,
    audit_id: UUID,
    user_id: UUID,
) -> dict[str, Any]:
    """Build an executive report envelope for a single audit.

    Includes scores, plain-English enriched findings, top priorities,
    and business-impact summary suitable for PDF/HTML export.
    """
    audit = db.get(AuditRun, audit_id)
    if audit is None:
        raise ValueError(f"Audit run {audit_id} not found")

    # Verify ownership
    prop = db.get(Property, audit.property_id)
    if prop is None or prop.user_id != user_id:
        raise ValueError("Access denied")

    findings = db.scalars(
        select(AuditFinding).where(AuditFinding.audit_run_id == audit_id)
    ).all()

    enriched_findings = enrich_findings([f.__dict__ for f in findings])

    # Top priorities: unresolved Critical/High, sorted by effort (Low first)
    severity_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Info": 4}
    effort_order = {"Low": 0, "Medium": 1, "High": 2}

    unresolved = [f for f in enriched_findings if not f.get("is_resolved")]
    top_priorities = sorted(
        unresolved,
        key=lambda f: (
            severity_order.get(f.get("severity", "Info"), 99),
            effort_order.get(f.get("effort", "Medium"), 99),
        ),
    )[:10]

    # Business impact summary
    critical_count = sum(1 for f in findings if f.severity == "Critical")
    high_count = sum(1 for f in findings if f.severity == "High")

    if critical_count > 0:
        impact_summary = (
            f"Your site has {critical_count} critical issue(s) that could significantly "
            "affect visibility, accessibility, or conversions. Address these first."
        )
    elif high_count > 0:
        impact_summary = (
            f"Your site has {high_count} high-priority issue(s) that should be fixed "
            "to improve search performance and user experience."
        )
    else:
        impact_summary = (
            "No critical or high-priority issues detected. Your site is in good shape — "
            "keep monitoring for new issues."
        )

    scores = {
        "health": audit.health_score,
        "seo": audit.seo_score,
        "aeo": audit.aeo_score,
        "geo": audit.geo_score,
        "wcag": audit.wcag_score,
    }

    return {
        "audit_id": str(audit.id),
        "target_url": audit.target_url,
        "status": audit.status,
        "scores": scores,
        "pages_crawled": audit.pages_crawled,
        "created_at": audit.created_at.isoformat() if audit.created_at else None,
        "completed_at": audit.completed_at.isoformat() if audit.completed_at else None,
        "findings": enriched_findings,
        "top_priorities": top_priorities,
        "impact_summary": impact_summary,
        "total_findings": len(findings),
        "resolved_count": sum(1 for f in findings if f.is_resolved),
        "property_name": prop.name,
    }
