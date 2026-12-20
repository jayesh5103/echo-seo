"""10-Principle Synthesizer & 7-Category Weighted Health Scorer with renormalization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.services.engines.types import EngineFinding, EngineResult

# Exact weights from 02-PRD.md Section 3
HEALTH_CATEGORY_WEIGHTS: dict[str, float] = {
    "technical_seo": 0.20,
    "content_eeat": 0.18,
    "onpage_images": 0.15,
    "schema_data": 0.10,
    "performance_cwv": 0.10,
    "aeo_geo": 0.12,
    "wcag_accessibility": 0.15,
}

_SEVERITY_ORDER: dict[str, int] = {
    "Critical": 0,
    "High": 1,
    "Medium": 2,
    "Low": 3,
    "Info": 4,
}


@dataclass
class SynthesizedScoreReport:
    """Normalized overall, pillar, and renormalized 7-category scores."""

    health_score: float | None
    seo_score: float | None
    aeo_score: float | None
    geo_score: float | None
    wcag_score: float | None
    category_scores: dict[str, float | None]
    effective_weights: dict[str, float]
    top_priorities: list[dict[str, Any]]


def compute_weighted_health_score(
    category_scores: dict[str, float | None],
) -> tuple[float | None, dict[str, float]]:
    """Compute 0-100 health score, renormalizing weights if any category is unmeasured (`None`)."""
    measured = {
        k: float(v)
        for k, v in category_scores.items()
        if k in HEALTH_CATEGORY_WEIGHTS and v is not None
    }
    if not measured:
        return None, {}

    raw_weight_sum = sum(HEALTH_CATEGORY_WEIGHTS[k] for k in measured)
    if raw_weight_sum <= 0:
        return None, {}

    effective_weights = {
        k: round(HEALTH_CATEGORY_WEIGHTS[k] / raw_weight_sum, 4) for k in measured
    }
    total = sum(measured[k] * (HEALTH_CATEGORY_WEIGHTS[k] / raw_weight_sum) for k in measured)
    return round(max(0.0, min(100.0, total)), 1), effective_weights


def _avg_scores(values: list[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    if not present:
        return None
    return round(sum(present) / len(present), 1)


def _infer_unblocks(finding: EngineFinding) -> str:
    if finding.pillar == "SEO":
        return "Organic crawlability, indexation, and classic SERP relevance"
    if finding.pillar == "AEO":
        return "Direct-answer extraction in Google AI Overviews and Answer Engines"
    if finding.pillar == "GEO":
        return "AI search citation eligibility and agentic workflow discovery"
    return "WCAG 2.2 AA compliance and keyboard/screen-reader usability"


def synthesize_audit_scores(
    *,
    seo_site: EngineResult | None,
    seo_pages: list[EngineResult],
    aeo_pages: list[EngineResult],
    geo_pages: list[EngineResult],
    agentic_res: EngineResult | None,
    wcag_pages: list[EngineResult],
    all_findings: list[EngineFinding],
) -> SynthesizedScoreReport:
    """Synthesize pillar scores, 7-category weighted health score, and prioritized actions."""
    seo_score = seo_site.score if seo_site else _avg_scores([p.score for p in seo_pages])
    aeo_score = _avg_scores([p.score for p in aeo_pages])
    geo_base = _avg_scores([p.score for p in geo_pages])
    if geo_base is not None and agentic_res and agentic_res.score is not None:
        geo_score: float | None = round((geo_base * 0.85) + (agentic_res.score * 0.15), 1)
    else:
        geo_score = geo_base
    wcag_score = _avg_scores([p.score for p in wcag_pages])

    tech_score = seo_site.subscores.get("site_technical") if seo_site else None
    if tech_score is None:
        tech_score = _avg_scores([p.subscores.get("technical") for p in seo_pages])

    onpage_score = _avg_scores([p.subscores.get("onpage") for p in seo_pages])
    images_score = _avg_scores([p.subscores.get("images") for p in seo_pages])
    onpage_images_score = _avg_scores([onpage_score, images_score])

    schema_score = _avg_scores([p.subscores.get("schema") for p in seo_pages])
    cwv_score = seo_site.subscores.get("cwv") if seo_site else None
    citability_score = _avg_scores([p.subscores.get("citability") for p in geo_pages])
    content_eeat_score = _avg_scores([onpage_score, citability_score])
    aeo_geo_score = _avg_scores([aeo_score, geo_score])

    category_scores: dict[str, float | None] = {
        "technical_seo": tech_score,
        "content_eeat": content_eeat_score,
        "onpage_images": onpage_images_score,
        "schema_data": schema_score,
        "performance_cwv": cwv_score,
        "aeo_geo": aeo_geo_score,
        "wcag_accessibility": wcag_score,
    }
    health_score, effective_weights = compute_weighted_health_score(category_scores)

    actionable = [f for f in all_findings if f.severity != "Info"]
    actionable.sort(key=lambda f: (_SEVERITY_ORDER.get(f.severity, 9), f.pillar, f.rule_id))

    seen_rules: set[str] = set()
    top_priorities: list[dict[str, Any]] = []
    for f in actionable:
        if f.rule_id in seen_rules:
            continue
        seen_rules.add(f.rule_id)
        top_priorities.append(
            {
                "rule_id": f.rule_id,
                "pillar": f.pillar,
                "severity": f.severity,
                "title": f.title,
                "evidence": f.evidence,
                "recommendation": f.recommendation,
                "effort": f.effort,
                "surface": f.surface,
                "unblocks": _infer_unblocks(f),
                "verify_check": f.verify_check,
            }
        )
        if len(top_priorities) >= 15:
            break

    return SynthesizedScoreReport(
        health_score=health_score,
        seo_score=seo_score,
        aeo_score=aeo_score,
        geo_score=geo_score,
        wcag_score=wcag_score,
        category_scores=category_scores,
        effective_weights=effective_weights,
        top_priorities=top_priorities,
    )
