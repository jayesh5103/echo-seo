"""End-to-end Stage 0 -> 4-Pillar -> Synthesis -> Fix Kit audit pipeline."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.url_safety import URLSafetyError, validate_url_strict
from app.models.entities import AuditFinding, AuditRun, CrawledPage, FixKitItem, Property
from app.services.crawler.bfs_crawler import CrawledPageRecord, CrawlSummary, crawl_site
from app.services.crawler.renderer import RenderResult, render_page
from app.services.engines.aeo_engine import analyze_page_aeo
from app.services.engines.agentic_engine import (
    analyze_agentic_readiness,
    probe_agentic_endpoints,
)
from app.services.engines.fix_kit_generator import generate_fix_kit
from app.services.engines.geo_engine import analyze_page_geo, probe_geo_discovery_endpoints
from app.services.engines.scorer import synthesize_audit_scores
from app.services.engines.seo_engine import analyze_page_seo, analyze_site_seo
from app.services.engines.transport_engine import run_transport_check
from app.services.engines.types import EngineFinding, EngineResult
from app.services.engines.wcag_engine import analyze_page_wcag
from app.services.exports.json_validator import validate_audit_envelope

logger = logging.getLogger(__name__)


def _update_stage(
    db: Session,
    audit_run: AuditRun,
    *,
    stage: str,
    progress_pct: int,
    status: str | None = None,
) -> None:
    if status is not None:
        audit_run.status = status
    audit_run.current_stage = stage
    audit_run.progress_pct = progress_pct
    db.commit()


async def execute_audit_pipeline(
    db: Session,
    audit_run: AuditRun,
    *,
    max_pages: int = 20,
    max_depth: int = 3,
    render_mode: str = "auto",
    capture_screenshots: bool = False,
    allow_local: bool = False,
    local_targets: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> AuditRun:
    """Execute full Stage 0 -> 4-pillar audit pipeline and persist all results."""
    settings = get_settings()
    audit_run.started_at = datetime.now(UTC)
    _update_stage(db, audit_run, stage="preflight", progress_pct=10, status="running")

    target_url = audit_run.target_url
    try:
        validate_url_strict(target_url, allow_local=allow_local, local_targets=local_targets)
    except URLSafetyError as exc:
        audit_run.status = "failed"
        audit_run.current_stage = "failed"
        audit_run.progress_pct = 100
        audit_run.error_message = f"Target URL rejected by SSRF guard: {exc}"
        audit_run.completed_at = datetime.now(UTC)
        db.commit()
        return audit_run

    try:
        artifacts_dir = settings.artifacts_path / "audits" / str(audit_run.id)
        transport_res = await run_transport_check(
            target_url,
            allow_local=allow_local,
            local_targets=local_targets,
            transport=transport,
        )
        home_render: RenderResult = await render_page(
            target_url,
            mode=render_mode,
            artifacts_dir=artifacts_dir,
            capture_screenshots=capture_screenshots,
            allow_local=allow_local,
            local_targets=local_targets,
            transport=transport,
        )

        # Anti-bot / WAF honesty gate on homepage render
        if home_render.waf_suspected:
            audit_run.status = "blocked_by_waf"
            audit_run.current_stage = "blocked_by_waf"
            audit_run.progress_pct = 100
            audit_run.error_message = (
                "Partial/Blocked — Crawler protection (WAF/anti-bot) detected; "
                "unmeasured categories are left null instead of scored as 0."
            )
            audit_run.completed_at = datetime.now(UTC)
            db.commit()
            return audit_run

        _update_stage(db, audit_run, stage="crawling", progress_pct=35)
        crawl: CrawlSummary = await crawl_site(
            target_url,
            max_pages=max_pages,
            max_depth=max_depth,
            allow_local=allow_local,
            local_targets=local_targets,
            transport=transport,
        )

        # If BFS halted immediately before capturing any pages due to WAF
        if crawl.crawl_blocked_reason == "blocked_by_waf" and crawl.pages_crawled == 0:
            audit_run.status = "blocked_by_waf"
            audit_run.current_stage = "blocked_by_waf"
            audit_run.progress_pct = 100
            audit_run.error_message = (
                "Partial/Blocked — Crawler protection detected during Stage 0 crawl."
            )
            audit_run.completed_at = datetime.now(UTC)
            db.commit()
            return audit_run

        # Ensure homepage is represented even if robots blocked BFS beyond start URL
        pages_to_eval: list[CrawledPageRecord] = list(crawl.pages)
        if not pages_to_eval and home_render.rendered_html:
            from app.services.crawler.bfs_crawler import url_hash as make_url_hash

            pages_to_eval = [
                CrawledPageRecord(
                    url=home_render.final_url,
                    url_hash=make_url_hash(home_render.final_url),
                    depth=0,
                    status_code=home_render.status_code,
                    html=home_render.rendered_html,
                    headers=home_render.headers,
                )
            ]

        geo_probe = await probe_geo_discovery_endpoints(
            target_url,
            allow_local=allow_local,
            local_targets=local_targets,
            transport=transport,
        )
        agentic_probe = await probe_agentic_endpoints(
            target_url,
            allow_local=allow_local,
            local_targets=local_targets,
            transport=transport,
        )

        _update_stage(db, audit_run, stage="evaluating_pillars", progress_pct=65)

        seo_page_map: dict[str, EngineResult] = {}
        aeo_pages: list[EngineResult] = []
        geo_pages: list[EngineResult] = []
        wcag_pages: list[EngineResult] = []
        all_findings: list[EngineFinding] = []
        page_rows_by_url: dict[str, CrawledPage] = {}
        pages_meta: list[dict[str, Any]] = []

        for idx, page_rec in enumerate(pages_to_eval):
            is_home = idx == 0
            effective_html = (
                home_render.rendered_html
                if is_home and home_render.rendered_html
                else page_rec.html
            )
            effective_headers = (
                home_render.headers if is_home and home_render.headers else page_rec.headers
            )
            js_gap = home_render.js_gap if is_home else None
            has_js_gap = bool(js_gap and js_gap.significant)

            seo_res = analyze_page_seo(
                effective_html,
                page_rec.url,
                headers=effective_headers,
                status_code=page_rec.status_code,
                is_homepage=is_home,
                js_gap=js_gap,
            )
            aeo_res = analyze_page_aeo(effective_html, page_rec.url)
            geo_res = analyze_page_geo(
                effective_html,
                page_rec.url,
                robots=crawl.robots_policy if is_home else None,
                headers=effective_headers,
                has_js_gap=has_js_gap,
                discovery_probe=geo_probe if is_home else None,
            )
            wcag_res = analyze_page_wcag(
                effective_html,
                page_rec.url,
                desktop_telemetry=home_render.desktop_dom_telemetry if is_home else None,
                mobile_telemetry=home_render.mobile_dom_telemetry if is_home else None,
                accessibility_tree=home_render.accessibility_tree if is_home else None,
            )

            seo_page_map[page_rec.url] = seo_res
            aeo_pages.append(aeo_res)
            geo_pages.append(geo_res)
            wcag_pages.append(wcag_res)

            all_findings.extend(seo_res.findings)
            all_findings.extend(aeo_res.findings)
            all_findings.extend(geo_res.findings)
            all_findings.extend(wcag_res.findings)

            crawled_row = CrawledPage(
                audit_run_id=audit_run.id,
                url=page_rec.url,
                url_hash=page_rec.url_hash,
                status_code=page_rec.status_code,
                depth=page_rec.depth,
                title=seo_res.metrics.get("title"),
                meta_description=seo_res.metrics.get("meta_description"),
                canonical_url=seo_res.metrics.get("canonical_url"),
                h1_text=seo_res.metrics.get("h1"),
                word_count=int(seo_res.metrics.get("word_count") or 0),
                has_js_gap=has_js_gap,
                seo_metrics_json={**seo_res.metrics, "score": seo_res.score},
                aeo_metrics_json={**aeo_res.metrics, "score": aeo_res.score},
                geo_metrics_json={**geo_res.metrics, "score": geo_res.score},
                wcag_metrics_json={**wcag_res.metrics, "score": wcag_res.score},
                desktop_screenshot_path=home_render.desktop_screenshot_path if is_home else None,
                mobile_screenshot_path=home_render.mobile_screenshot_path if is_home else None,
            )
            db.add(crawled_row)
            page_rows_by_url[page_rec.url] = crawled_row
            pages_meta.append(
                {
                    "url": page_rec.url,
                    "status_code": page_rec.status_code,
                    "title": seo_res.metrics.get("title"),
                    "meta_description": seo_res.metrics.get("meta_description"),
                    "canonical_url": seo_res.metrics.get("canonical_url"),
                    "open_graph": seo_res.metrics.get("open_graph"),
                    "has_js_gap": has_js_gap,
                }
            )

        db.flush()  # Assign CrawledPage UUIDs

        seo_site = analyze_site_seo(
            crawl,
            seo_page_map,
            transport_findings=transport_res.get("findings") or [],
        )
        all_findings.extend(seo_site.findings)

        agentic_res = analyze_agentic_readiness(
            home_render.rendered_html or (pages_to_eval[0].html if pages_to_eval else ""),
            target_url,
            headers=home_render.headers,
            endpoint_probe=agentic_probe,
        )
        all_findings.extend(agentic_res.findings)

        _update_stage(db, audit_run, stage="synthesizing", progress_pct=85)

        synthesized = synthesize_audit_scores(
            seo_site=seo_site,
            seo_pages=list(seo_page_map.values()),
            aeo_pages=aeo_pages,
            geo_pages=geo_pages,
            agentic_res=agentic_res,
            wcag_pages=wcag_pages,
            all_findings=all_findings,
        )

        # Persist AuditFinding rows
        for finding in all_findings:
            page_row = page_rows_by_url.get(finding.page_url) if finding.page_url else None
            db.add(
                AuditFinding(
                    audit_run_id=audit_run.id,
                    crawled_page_id=page_row.id if page_row else None,
                    pillar=finding.pillar,
                    category=finding.category,
                    rule_id=finding.rule_id,
                    severity=finding.severity,
                    wcag_level=finding.wcag_level,
                    title=finding.title[:255],
                    evidence=finding.evidence,
                    recommendation=finding.recommendation,
                    effort=finding.effort,
                    surface=finding.surface,
                    verify_check=finding.verify_check,
                )
            )

        # Generate and persist Fix Kit items
        fix_items = generate_fix_kit(
            target_url=target_url,
            findings=all_findings,
            pages_meta=pages_meta,
            robots_raw_text=crawl.robots_policy.raw_text,
        )
        for item in fix_items:
            db.add(
                FixKitItem(
                    audit_run_id=audit_run.id,
                    filename=item.filename,
                    file_type=item.file_type,
                    target_location=item.target_location,
                    content=item.content,
                    ready_to_paste=item.ready_to_paste,
                    unconfirmed_facts_json=item.unconfirmed_facts,
                )
            )

        envelope: dict[str, Any] = {
            "schema_version": "1.0.0",
            "audit_id": str(audit_run.id),
            "property_id": str(audit_run.property_id),
            "target_url": target_url,
            "status": "completed",
            "scores": {
                "health": synthesized.health_score,
                "seo": synthesized.seo_score,
                "aeo": synthesized.aeo_score,
                "geo": synthesized.geo_score,
                "wcag": synthesized.wcag_score,
            },
            "category_scores": synthesized.category_scores,
            "effective_weights": synthesized.effective_weights,
            "transport": {
                "tls": transport_res.get("tls"),
                "headers": transport_res.get("headers"),
                "http_to_https": transport_res.get("http_to_https"),
            },
            "agentic": agentic_res.metrics,
            "pages": pages_meta,
            "findings": [f.to_dict() for f in all_findings],
            "top_priorities": synthesized.top_priorities,
            "search_telemetry_metrics": {
                "gsc_connected": False,
                "search_volume": None,
                "keyword_difficulty": None,
                "serp_position": None,
            },
            "honesty_checks": [],
        }
        envelope["honesty_checks"] = validate_audit_envelope(envelope)

        audit_run.health_score = synthesized.health_score
        audit_run.seo_score = synthesized.seo_score
        audit_run.aeo_score = synthesized.aeo_score
        audit_run.geo_score = synthesized.geo_score
        audit_run.wcag_score = synthesized.wcag_score
        audit_run.pages_crawled = len(pages_to_eval)
        audit_run.category_scores_json = {
            "scores": synthesized.category_scores,
            "weights": synthesized.effective_weights,
        }
        audit_run.audit_envelope_json = envelope
        audit_run.status = "completed"
        audit_run.current_stage = "completed"
        audit_run.progress_pct = 100
        audit_run.completed_at = datetime.now(UTC)

        prop = db.get(Property, audit_run.property_id)
        if prop is not None:
            prop.last_audited_at = audit_run.completed_at

        db.commit()
        db.refresh(audit_run)
        return audit_run

    except Exception as exc:  # pragma: no cover - defensive runtime guard
        logger.exception("Audit pipeline failed for audit_id=%s", audit_run.id)
        audit_run.status = "failed"
        audit_run.current_stage = "failed"
        audit_run.progress_pct = 100
        audit_run.error_message = f"Audit pipeline error ({type(exc).__name__})"
        audit_run.completed_at = datetime.now(UTC)
        db.commit()
        return audit_run


def ensure_uuid(val: str | uuid.UUID) -> uuid.UUID:
    """Coerce string or UUID into uuid.UUID."""
    return val if isinstance(val, uuid.UUID) else uuid.UUID(val)
