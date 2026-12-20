"""PageSpeed Insights (PSI) v5 client with CWV (LCP/INP/CLS) & AGENTIC_BROWSING X/N."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.redaction import redact_secrets
from app.services.engines.agentic_engine import format_agentic_browsing_fraction
from app.services.google.oauth import ensure_google_https_url

PSI_RUN_URL = "https://pagespeedonline.googleapis.com/pagespeedonline/v5/runPagespeed"
DEFAULT_PSI_CATEGORIES = ("PERFORMANCE", "ACCESSIBILITY", "SEO", "BEST_PRACTICES")


class PsiApiError(ValueError):
    """Raised when PageSpeed Insights v5 API returns an error."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(redact_secrets(message))
        self.status_code = status_code


def _extract_metric_p75(metrics_dict: dict[str, Any], key: str) -> float | None:
    entry = metrics_dict.get(key)
    if not isinstance(entry, dict):
        return None
    p75 = entry.get("percentile")
    if p75 is None:
        return None
    return float(p75)


def _extract_agentic_fraction(lh: dict[str, Any]) -> str | None:
    """Extract Lighthouse AGENTIC_BROWSING pass fraction strictly as `X/N`."""
    cats = lh.get("categories") or {}
    agentic_cat = cats.get("agentic-browsing") or cats.get("AGENTIC_BROWSING")
    if not isinstance(agentic_cat, dict):
        return None
    audit_refs = agentic_cat.get("auditRefs") or []
    audits = lh.get("audits") or {}
    if not audit_refs:
        return None
    passed = 0
    total = 0
    for ref in audit_refs:
        audit_id = ref.get("id")
        if not audit_id or audit_id not in audits:
            continue
        score = audits[audit_id].get("score")
        if score is None:
            continue
        total += 1
        if float(score) >= 0.9:
            passed += 1
    return format_agentic_browsing_fraction(passed, total)


def parse_psi_response(data: dict[str, Any], *, url: str, strategy: str) -> dict[str, Any]:
    """Parse PSI v5 JSON into normalized Lighthouse scores, LCP/INP/CLS, and X/N agentic."""
    lh = data.get("lighthouseResult") or {}
    cats = lh.get("categories") or {}
    audits = lh.get("audits") or {}

    def _cat_score(key: str) -> float | None:
        cat = cats.get(key)
        if not isinstance(cat, dict) or cat.get("score") is None:
            return None
        return round(float(cat["score"]) * 100.0, 1)

    loading = (data.get("loadingExperience") or {}).get("metrics") or {}
    field_lcp = _extract_metric_p75(loading, "LARGEST_CONTENTFUL_PAINT_MS")
    field_inp = _extract_metric_p75(loading, "INTERACTION_TO_NEXT_PAINT")
    field_cls_raw = _extract_metric_p75(loading, "CUMULATIVE_LAYOUT_SHIFT_SCORE")
    field_cls = round(field_cls_raw / 100.0, 3) if field_cls_raw is not None else None

    lab_lcp = (audits.get("largest-contentful-paint") or {}).get("numericValue")
    lab_cls = (audits.get("cumulative-layout-shift") or {}).get("numericValue")
    lab_tbt = (audits.get("total-blocking-time") or {}).get("numericValue")

    return {
        "url": url,
        "strategy": strategy,
        "categories": {
            "performance": _cat_score("performance"),
            "accessibility": _cat_score("accessibility"),
            "seo": _cat_score("seo"),
            "best_practices": _cat_score("best-practices"),
        },
        "field_cwv": {
            "lcp_ms": field_lcp,
            "inp_ms": field_inp,
            "cls": field_cls,
        },
        "lab_metrics": {
            "lcp_ms": round(float(lab_lcp), 1) if lab_lcp is not None else None,
            "cls": round(float(lab_cls), 3) if lab_cls is not None else None,
            "tbt_ms": round(float(lab_tbt), 1) if lab_tbt is not None else None,
        },
        "agentic_browsing_fraction": _extract_agentic_fraction(lh),
    }


async def run_pagespeed_insights(
    target_url: str,
    *,
    strategy: str = "mobile",
    api_key: str | None = None,
    categories: tuple[str, ...] = DEFAULT_PSI_CATEGORIES,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Run PageSpeed Insights v5 analysis (LCP/INP/CLS + Lighthouse + AGENTIC_BROWSING X/N)."""
    ensure_google_https_url(PSI_RUN_URL)
    params: list[tuple[str, str | int | float | bool | None]] = [
        ("url", target_url),
        ("strategy", strategy.lower()),
    ]
    for cat in categories:
        params.append(("category", cat))
    if api_key:
        params.append(("key", api_key.strip()))

    async with httpx.AsyncClient(timeout=30.0, transport=transport, verify=True) as client:
        resp = await client.get(PSI_RUN_URL, params=params)
    if resp.status_code >= 400:
        raise PsiApiError(
            f"PSI v5 request failed ({resp.status_code}): {resp.text[:200]}",
            status_code=resp.status_code,
        )
    return parse_psi_response(resp.json(), url=target_url, strategy=strategy.lower())
