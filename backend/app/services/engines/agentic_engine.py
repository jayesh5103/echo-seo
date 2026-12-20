"""Agentic Web readiness engine: ARD, ai-catalog, RSL 1.0, WebMCP & Lighthouse fraction."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup, Tag

from app.services.crawler.fetcher import safe_fetch
from app.services.engines.types import EngineFinding, EngineResult, compute_deduction_score

_WEBMCP_RE = re.compile(
    r"(?:navigator|document|window)\.modelContext(?:\.registerTool|\.provideContext)?",
    re.IGNORECASE,
)
_RSL_REL_RE = re.compile(r"\blicense\b", re.IGNORECASE)


async def probe_agentic_endpoints(
    origin_url: str,
    *,
    allow_local: bool = False,
    local_targets: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Probe `/.well-known/ard.json` and `/ai-catalog.json` via SSRF-safe fetcher."""
    parsed = urlparse(origin_url)
    ard_url = urlunparse((parsed.scheme, parsed.netloc, "/.well-known/ard.json", "", "", ""))
    cat_url = urlunparse((parsed.scheme, parsed.netloc, "/ai-catalog.json", "", "", ""))

    ard_res = await safe_fetch(
        ard_url,
        max_bytes=256 * 1024,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )
    cat_res = await safe_fetch(
        cat_url,
        max_bytes=256 * 1024,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )

    ard_valid = False
    if not ard_res.error and ard_res.status_code == 200:
        try:
            ard_valid = isinstance(json.loads(ard_res.text), dict)
        except json.JSONDecodeError:
            ard_valid = False

    cat_valid = False
    if not cat_res.error and cat_res.status_code == 200:
        try:
            cat_valid = isinstance(json.loads(cat_res.text), (dict, list))
        except json.JSONDecodeError:
            cat_valid = False

    return {
        "ard_json": {"present": ard_valid, "status_code": ard_res.status_code},
        "ai_catalog_json": {"present": cat_valid, "status_code": cat_res.status_code},
    }


def format_agentic_browsing_fraction(passed: int | None, total: int | None) -> str | None:
    """Format Lighthouse `AGENTIC_BROWSING` strictly as `X/N` (never a percentage)."""
    if passed is None or total is None or total <= 0:
        return None
    clamped = max(0, min(passed, total))
    return f"{clamped}/{total}"


def analyze_agentic_readiness(
    html: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    endpoint_probe: dict[str, Any] | None = None,
    lighthouse_agentic_passed: int | None = None,
    lighthouse_agentic_total: int | None = None,
) -> EngineResult:
    """Inspect HTML, headers, and endpoints for Agentic Web & WebMCP readiness."""
    soup = BeautifulSoup(html, "lxml")
    lower_headers = {k.lower(): v for k, v in (headers or {}).items()}
    findings: list[EngineFinding] = []

    # 1. WebMCP modelContext registration detection
    script_text = "\n".join(
        (s.string or s.get_text() or "") for s in soup.find_all("script") if isinstance(s, Tag)
    )
    webmcp_detected = _WEBMCP_RE.search(script_text) is not None

    # 2. RSL 1.0 licensing link/header
    rsl_link = soup.find("link", attrs={"rel": _RSL_REL_RE})
    rsl_header = lower_headers.get("rsl") or lower_headers.get("x-rsl-license")
    rsl_present = rsl_link is not None or bool(rsl_header)

    # 3. Interactive action clarity for browser agents
    forms = soup.find_all("form")
    unnamed_forms = 0
    for form in forms:
        if not isinstance(form, Tag):
            continue
        has_name = bool(
            form.get("aria-label") or form.get("aria-labelledby") or form.get("name")
        )
        if not has_name:
            unnamed_forms += 1

    if unnamed_forms > 0:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="Agentic",
                rule_id="agentic-unnamed-forms",
                severity="Low",
                title=f"{unnamed_forms} <form> elements lack accessible agent labels",
                evidence=f"{unnamed_forms} of {len(forms)} forms lack aria-label/name",
                recommendation=(
                    "Add descriptive aria-label or aria-labelledby on <form> elements so "
                    "browser agents and screen readers can distinguish actions."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect <form> elements for aria-label or aria-labelledby.",
                page_url=url,
            )
        )

    probe = endpoint_probe or {}
    ard_present = bool(probe.get("ard_json", {}).get("present"))
    cat_present = bool(probe.get("ai_catalog_json", {}).get("present"))

    if not webmcp_detected and not ard_present:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="Agentic",
                rule_id="agentic-discovery-optional",
                severity="Info",
                title="No WebMCP modelContext or /.well-known/ard.json published",
                evidence="0 WebMCP registrations and no ard.json detected",
                recommendation=(
                    "Advisory: expose key interactive workflows via WebMCP "
                    "(navigator.modelContext) or /.well-known/ard.json if targeting agent clients."
                ),
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Check navigator.modelContext or /.well-known/ard.json availability.",
                page_url=url,
            )
        )

    fraction = format_agentic_browsing_fraction(
        lighthouse_agentic_passed, lighthouse_agentic_total
    )
    score = compute_deduction_score(findings)

    return EngineResult(
        pillar="GEO",
        score=score,
        subscores={"agentic_readiness": score},
        metrics={
            "webmcp_detected": webmcp_detected,
            "rsl_present": rsl_present,
            "ard_json_present": ard_present,
            "ai_catalog_present": cat_present,
            "forms_total": len(forms),
            "unnamed_forms": unnamed_forms,
            "lighthouse_agentic_browsing": fraction,
        },
        findings=findings,
    )
