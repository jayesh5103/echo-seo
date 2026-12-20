"""Drift baseline capture and live comparison persistence service."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import httpx
from bs4 import BeautifulSoup, Tag
from sqlalchemy.orm import Session

from app.models.entities import DriftBaseline, DriftComparison, Property
from app.services.crawler.bfs_crawler import normalize_crawl_url, url_hash
from app.services.crawler.fetcher import safe_fetch
from app.services.drift.diff_engine import compute_drift_diff
from app.services.engines.schema_engine import analyze_structured_data
from app.services.engines.wcag_engine import analyze_page_wcag

_WS_RE = re.compile(r"\s+")


def _clean(raw: str | None) -> str:
    return _WS_RE.sub(" ", raw or "").strip()


def extract_snapshot_from_html(
    *,
    url: str,
    html: str,
    status_code: int | None = 200,
    headers: dict[str, str] | None = None,
    cwv: dict[str, Any] | None = None,
    wcag_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract normalized SEO, schema, and WCAG snapshot dictionary from HTML."""
    soup = BeautifulSoup(html, "lxml")
    lower_headers = {k.lower(): v for k, v in (headers or {}).items()}

    title_el = soup.find("title")
    title = _clean(title_el.get_text(" ", strip=True)) if title_el else None

    meta_desc_el = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    meta_desc = (
        _clean(str(meta_desc_el.get("content", ""))) if isinstance(meta_desc_el, Tag) else None
    )

    canonical_el = soup.find("link", attrs={"rel": lambda v: bool(v and "canonical" in v)})
    canonical_url = (
        _clean(str(canonical_el.get("href", ""))) if isinstance(canonical_el, Tag) else None
    )

    robots_el = soup.find("meta", attrs={"name": re.compile(r"^robots$", re.I)})
    meta_robots = (
        _clean(str(robots_el.get("content", ""))) if isinstance(robots_el, Tag) else ""
    )
    x_robots = _clean(lower_headers.get("x-robots-tag", ""))
    robots_directive = " | ".join(p for p in (meta_robots, x_robots) if p) or None

    headings_json = {
        level: [
            _clean(tag.get_text(" ", strip=True))
            for tag in soup.find_all(level)
            if isinstance(tag, Tag) and _clean(tag.get_text(" ", strip=True))
        ][:25]
        for level in ("h1", "h2", "h3")
    }

    schema_res = analyze_structured_data(html, page_url=url)
    schema_json = schema_res.jsonld_blocks
    schema_digest_input = json.dumps(schema_json, sort_keys=True, separators=(",", ":"))
    schema_sha256 = hashlib.sha256(schema_digest_input.encode("utf-8")).hexdigest()
    html_sha256 = hashlib.sha256(html.encode("utf-8", errors="replace")).hexdigest()

    resolved_wcag = wcag_summary
    if resolved_wcag is None and html.strip():
        wcag_res = analyze_page_wcag(html, url)
        resolved_wcag = {
            "aa_failures": wcag_res.metrics.get("aa_failure_count", 0),
            "contrast_failures": (wcag_res.metrics.get("contrast") or {}).get(
                "aa_failure_count", 0
            ),
            "target_failures": wcag_res.metrics.get("small_targets_count", 0),
        }

    normalized_url = normalize_crawl_url(url)
    return {
        "url": normalized_url,
        "url_hash": url_hash(normalized_url),
        "status_code": status_code,
        "title": title or None,
        "meta_description": meta_desc or None,
        "canonical_url": canonical_url or None,
        "robots_directive": robots_directive,
        "headings_json": headings_json,
        "schema_json": schema_json,
        "cwv_json": cwv,
        "wcag_summary_json": resolved_wcag,
        "html_sha256": html_sha256,
        "schema_sha256": schema_sha256,
    }


async def capture_baseline(
    db: Session,
    prop: Property,
    *,
    url: str,
    label: str | None = None,
    raw_html: str | None = None,
    cwv: dict[str, Any] | None = None,
    allow_local: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
) -> DriftBaseline:
    """Capture a persistent DriftBaseline snapshot for `url`."""
    status_code: int | None = 200
    headers: dict[str, str] = {}
    html = raw_html or ""

    if raw_html is None:
        res = await safe_fetch(url, allow_local=allow_local, transport=transport)
        status_code = res.status_code
        headers = res.headers
        html = res.text

    snap = extract_snapshot_from_html(
        url=url,
        html=html,
        status_code=status_code,
        headers=headers,
        cwv=cwv,
    )
    baseline = DriftBaseline(
        property_id=prop.id,
        url=snap["url"],
        url_hash=snap["url_hash"],
        label=label,
        status_code=snap["status_code"],
        title=snap["title"],
        meta_description=snap["meta_description"],
        canonical_url=snap["canonical_url"],
        robots_directive=snap["robots_directive"],
        headings_json=snap["headings_json"],
        schema_json=snap["schema_json"],
        cwv_json=snap["cwv_json"],
        wcag_summary_json=snap["wcag_summary_json"],
        html_sha256=snap["html_sha256"],
        schema_sha256=snap["schema_sha256"],
    )
    db.add(baseline)
    db.commit()
    db.refresh(baseline)
    return baseline


async def compare_against_baseline(
    db: Session,
    baseline: DriftBaseline,
    *,
    raw_html: str | None = None,
    status_code: int | None = None,
    headers: dict[str, str] | None = None,
    cwv: dict[str, Any] | None = None,
    wcag_summary: dict[str, Any] | None = None,
    allow_local: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
) -> DriftComparison:
    """Compare live URL (or provided snapshot) against `baseline` and persist comparison."""
    eff_status = status_code if status_code is not None else 200
    eff_headers = headers or {}
    eff_html = raw_html or ""

    if raw_html is None:
        res = await safe_fetch(baseline.url, allow_local=allow_local, transport=transport)
        eff_status = res.status_code if res.status_code is not None else 500
        eff_headers = res.headers
        eff_html = res.text

    current_snap = extract_snapshot_from_html(
        url=baseline.url,
        html=eff_html,
        status_code=eff_status,
        headers=eff_headers,
        cwv=cwv,
        wcag_summary=wcag_summary,
    )
    baseline_dict = {
        "status_code": baseline.status_code,
        "title": baseline.title,
        "meta_description": baseline.meta_description,
        "canonical_url": baseline.canonical_url,
        "robots_directive": baseline.robots_directive,
        "headings_json": baseline.headings_json,
        "schema_json": baseline.schema_json,
        "cwv_json": baseline.cwv_json,
        "wcag_summary_json": baseline.wcag_summary_json,
        "html_sha256": baseline.html_sha256,
        "schema_sha256": baseline.schema_sha256,
    }
    diff = compute_drift_diff(baseline_dict, current_snap)

    comparison = DriftComparison(
        baseline_id=baseline.id,
        url_hash=baseline.url_hash,
        critical_count=diff["critical_count"],
        warning_count=diff["warning_count"],
        info_count=diff["info_count"],
        diff_results_json=diff["diffs"],
    )
    db.add(comparison)
    db.commit()
    db.refresh(comparison)
    return comparison
