"""Google Search Console client: Sites, Analytics, Quick Wins, Inspection & Sitemaps."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.redaction import redact_secrets
from app.models.entities import GscMetricDaily
from app.services.google.oauth import GoogleAuthError, ensure_google_https_url

GSC_WEBMASTERS_BASE = "https://searchconsole.googleapis.com/webmasters/v3"
GSC_INSPECTION_URL = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"

GSC_ANOMALY_START = date(2025, 5, 13)
GSC_ANOMALY_END = date(2026, 4, 27)
GSC_INSPECTION_DAILY_QUOTA = 2000
GSC_ROW_LIMIT = 25000
GSC_CACHE_TTL_HOURS = 6


class GscApiError(ValueError):
    """Raised when Google Search Console API returns an error or rate limit."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(redact_secrets(message))
        self.status_code = status_code


def check_gsc_logging_caveat(start_date: date, end_date: date) -> dict[str, Any]:
    """Return GSC logging-error caveat metadata when range overlaps 2025-05-13..2026-04-27."""
    overlaps = start_date <= GSC_ANOMALY_END and end_date >= GSC_ANOMALY_START
    return {
        "has_logging_caveat": overlaps,
        "anomaly_window": (
            f"{GSC_ANOMALY_START.isoformat()} to {GSC_ANOMALY_END.isoformat()}"
            if overlaps
            else None
        ),
        "message": (
            "GSC logging anomaly (2025-05-13 to 2026-04-27): impressions, CTR, and average "
            "position may be affected; Web totals also include AI Mode queries."
            if overlaps
            else "Standard Web totals include Google Search and AI Mode traffic."
        ),
    }


def _encoded_site_url(site_url: str) -> str:
    return quote(site_url.strip(), safe="")


def _auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


async def list_gsc_sites(
    access_token: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[dict[str, str]]:
    """Fetch verified Search Console properties (`sites.list`)."""
    url = f"{GSC_WEBMASTERS_BASE}/sites"
    ensure_google_https_url(url)
    async with httpx.AsyncClient(timeout=15.0, transport=transport, verify=True) as client:
        resp = await client.get(url, headers=_auth_headers(access_token))
    if resp.status_code >= 400:
        raise GscApiError(
            f"GSC sites.list failed ({resp.status_code}): {resp.text[:200]}",
            status_code=resp.status_code,
        )
    entries = resp.json().get("siteEntry") or []
    return [
        {
            "site_url": str(item.get("siteUrl", "")),
            "permission_level": str(item.get("permissionLevel", "")),
        }
        for item in entries
        if item.get("siteUrl")
    ]


async def query_search_analytics(
    access_token: str,
    site_url: str,
    *,
    start_date: date,
    end_date: date,
    dimensions: list[str] | None = None,
    row_limit: int = GSC_ROW_LIMIT,
    max_pages: int = 4,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Query GSC `searchanalytics.query` with auto-pagination + separate dimensionless totals."""
    encoded_site = _encoded_site_url(site_url)
    url = f"{GSC_WEBMASTERS_BASE}/sites/{encoded_site}/searchAnalytics/query"
    ensure_google_https_url(url)

    dims = dimensions if dimensions is not None else ["date", "query", "page"]
    rows: list[dict[str, Any]] = []
    totals: dict[str, float] = {"clicks": 0.0, "impressions": 0.0, "ctr": 0.0, "position": 0.0}

    async with httpx.AsyncClient(timeout=20.0, transport=transport, verify=True) as client:
        # 1. Separate dimensionless totals call (exact site totals without truncation bias)
        totals_resp = await client.post(
            url,
            headers=_auth_headers(access_token),
            json={
                "startDate": start_date.isoformat(),
                "endDate": end_date.isoformat(),
                "dataState": "all",
            },
        )
        if totals_resp.status_code >= 400:
            raise GscApiError(
                f"GSC totals query failed ({totals_resp.status_code}): {totals_resp.text[:200]}",
                status_code=totals_resp.status_code,
            )
        t_rows = totals_resp.json().get("rows") or []
        if t_rows:
            t0 = t_rows[0]
            totals = {
                "clicks": float(t0.get("clicks") or 0),
                "impressions": float(t0.get("impressions") or 0),
                "ctr": float(t0.get("ctr") or 0.0),
                "position": float(t0.get("position") or 0.0),
            }

        # 2. Paginated dimensional query
        start_row = 0
        for _ in range(max_pages):
            resp = await client.post(
                url,
                headers=_auth_headers(access_token),
                json={
                    "startDate": start_date.isoformat(),
                    "endDate": end_date.isoformat(),
                    "dimensions": dims,
                    "rowLimit": row_limit,
                    "startRow": start_row,
                    "dataState": "all",
                },
            )
            if resp.status_code >= 400:
                raise GscApiError(
                    f"GSC query failed ({resp.status_code}): {resp.text[:200]}",
                    status_code=resp.status_code,
                )
            batch = resp.json().get("rows") or []
            rows.extend(batch)
            if len(batch) < row_limit:
                break
            start_row += row_limit

    return {
        "site_url": site_url,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "dimensions": dims,
        "totals": totals,
        "rows": rows,
        "caveat": check_gsc_logging_caveat(start_date, end_date),
    }


def detect_quick_wins(
    rows: list[dict[str, Any]],
    *,
    min_impressions: int = 50,
    min_position: float = 4.0,
    max_position: float = 10.0,
    max_ctr: float = 0.04,
) -> list[dict[str, Any]]:
    """Find ranking queries in positions 4.0-10.0 with high impressions and low CTR."""
    opportunities: list[dict[str, Any]] = []
    for row in rows:
        pos = float(row.get("position") or 0.0)
        imps = int(row.get("impressions") or 0)
        clicks = int(row.get("clicks") or 0)
        ctr = float(row.get("ctr") or 0.0)
        if min_position <= pos <= max_position and imps >= min_impressions and ctr < max_ctr:
            query_text = str(row.get("query_text") or "")
            page_url = str(row.get("page_url") or "")
            if not query_text and isinstance(row.get("keys"), list) and row["keys"]:
                query_text = str(row["keys"][0])
                if len(row["keys"]) > 1:
                    page_url = str(row["keys"][1])
            opportunities.append(
                {
                    "query": query_text,
                    "page_url": page_url,
                    "clicks": clicks,
                    "impressions": imps,
                    "ctr": round(ctr, 4),
                    "position": round(pos, 2),
                    "potential_extra_clicks": max(1, round(imps * max_ctr) - clicks),
                }
            )
    opportunities.sort(key=lambda item: (-item["impressions"], item["position"]))
    return opportunities[:50]


async def inspect_gsc_url(
    access_token: str,
    site_url: str,
    inspection_url: str,
    *,
    language_code: str = "en-US",
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Call GSC `urlInspection.index.inspect` (2,000 queries/day quota per property)."""
    ensure_google_https_url(GSC_INSPECTION_URL)
    async with httpx.AsyncClient(timeout=15.0, transport=transport, verify=True) as client:
        resp = await client.post(
            GSC_INSPECTION_URL,
            headers=_auth_headers(access_token),
            json={
                "inspectionUrl": inspection_url,
                "siteUrl": site_url,
                "languageCode": language_code,
            },
        )
    if resp.status_code >= 400:
        raise GscApiError(
            f"GSC URL inspection failed ({resp.status_code}): {resp.text[:200]}",
            status_code=resp.status_code,
        )
    result = resp.json().get("inspectionResult") or {}
    index_status = result.get("indexStatusResult") or {}
    return {
        "inspection_url": inspection_url,
        "verdict": index_status.get("verdict"),
        "coverage_state": index_status.get("coverageState"),
        "indexing_state": index_status.get("indexingState"),
        "robots_txt_state": index_status.get("robotsTxtState"),
        "page_fetch_state": index_status.get("pageFetchState"),
        "google_canonical": index_status.get("googleCanonical"),
        "user_canonical": index_status.get("userCanonical"),
        "last_crawl_time": index_status.get("lastCrawlTime"),
        "daily_quota_limit": GSC_INSPECTION_DAILY_QUOTA,
    }


async def list_gsc_sitemaps(
    access_token: str,
    site_url: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[dict[str, Any]]:
    """Fetch sitemaps submitted to Google Search Console (`sitemaps.list`)."""
    encoded_site = _encoded_site_url(site_url)
    url = f"{GSC_WEBMASTERS_BASE}/sites/{encoded_site}/sitemaps"
    ensure_google_https_url(url)
    async with httpx.AsyncClient(timeout=15.0, transport=transport, verify=True) as client:
        resp = await client.get(url, headers=_auth_headers(access_token))
    if resp.status_code >= 400:
        raise GscApiError(
            f"GSC sitemaps.list failed ({resp.status_code}): {resp.text[:200]}",
            status_code=resp.status_code,
        )
    sitemaps = resp.json().get("sitemap") or []
    return [
        {
            "path": sm.get("path"),
            "last_submitted": sm.get("lastSubmitted"),
            "last_downloaded": sm.get("lastDownloaded"),
            "is_pending": bool(sm.get("isPending", False)),
            "is_sitemaps_index": bool(sm.get("isSitemapsIndex", False)),
            "warnings": int(sm.get("warnings") or 0),
            "errors": int(sm.get("errors") or 0),
            "contents": sm.get("contents") or [],
        }
        for sm in sitemaps
    ]


def is_gsc_cache_fresh(
    db: Session,
    property_id: uuid.UUID,
    *,
    ttl_hours: int = GSC_CACHE_TTL_HOURS,
) -> bool:
    """Return True if GSC daily metrics for `property_id` were synced within `ttl_hours`."""
    latest = db.scalar(
        select(GscMetricDaily.synced_at)
        .where(GscMetricDaily.property_id == property_id)
        .order_by(GscMetricDaily.synced_at.desc())
        .limit(1)
    )
    if latest is None:
        return False
    aware_latest = latest if latest.tzinfo is not None else latest.replace(tzinfo=UTC)
    return aware_latest >= datetime.now(UTC) - timedelta(hours=ttl_hours)


def persist_gsc_daily_rows(
    db: Session,
    property_id: uuid.UUID,
    rows: list[dict[str, Any]],
    *,
    start_date: date,
    end_date: date,
    dimensions: list[str],
) -> int:
    """Replace cached GSC metrics in `[start_date, end_date]` and store new rows."""
    db.execute(
        delete(GscMetricDaily).where(
            GscMetricDaily.property_id == property_id,
            GscMetricDaily.metric_date >= start_date,
            GscMetricDaily.metric_date <= end_date,
        )
    )
    now = datetime.now(UTC)
    dim_idx = {d: i for i, d in enumerate(dimensions)}
    dedup: dict[tuple[date, str, str, str, str], GscMetricDaily] = {}

    for row in rows:
        keys = row.get("keys") or []
        d_raw = keys[dim_idx["date"]] if "date" in dim_idx and len(keys) > dim_idx["date"] else None
        metric_dt = date.fromisoformat(str(d_raw)) if d_raw else end_date
        page_url = (
            str(keys[dim_idx["page"]])[:1024]
            if "page" in dim_idx and len(keys) > dim_idx["page"]
            else ""
        )
        query_text = (
            str(keys[dim_idx["query"]])[:512]
            if "query" in dim_idx and len(keys) > dim_idx["query"]
            else ""
        )
        device = (
            str(keys[dim_idx["device"]])[:16]
            if "device" in dim_idx and len(keys) > dim_idx["device"]
            else "ALL"
        )
        country = (
            str(keys[dim_idx["country"]])[:8]
            if "country" in dim_idx and len(keys) > dim_idx["country"]
            else "ALL"
        )
        key_tuple = (metric_dt, page_url, query_text, device, country)
        dedup[key_tuple] = GscMetricDaily(
            property_id=property_id,
            metric_date=metric_dt,
            page_url=page_url,
            query_text=query_text,
            device=device,
            country=country,
            clicks=int(row.get("clicks") or 0),
            impressions=int(row.get("impressions") or 0),
            ctr=float(row.get("ctr") or 0.0),
            position=float(row.get("position") or 0.0),
            synced_at=now,
        )

    for obj in dedup.values():
        db.add(obj)
    db.commit()
    return len(dedup)


def ensure_token_or_400(exc: GoogleAuthError | GscApiError) -> str:
    """Return safe error message for API layers."""
    return str(exc)
