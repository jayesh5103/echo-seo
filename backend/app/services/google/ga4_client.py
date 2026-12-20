"""Google Analytics 4 (GA4) Admin/Data client, AI Assistants channel & audit correlation."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.redaction import redact_secrets
from app.models.entities import AuditRun, CrawledPage, Ga4MetricDaily, GscMetricDaily
from app.services.google.oauth import ensure_google_https_url

GA4_ADMIN_SUMMARIES_URL = "https://analyticsadmin.googleapis.com/v1beta/accountSummaries"
GA4_DATA_BASE = "https://analyticsdata.googleapis.com/v1beta"
GA4_CACHE_TTL_HOURS = 6

AI_ASSISTANT_DOMAINS = (
    "chatgpt.com",
    "chat.openai.com",
    "perplexity.ai",
    "claude.ai",
    "gemini.google.com",
    "copilot.microsoft.com",
    "grok.com",
    "x.ai",
    "deepseek.com",
    "poe.com",
    "you.com",
)

GA4_AI_CHANNEL_CAVEAT = (
    "GA4's 'AI Assistants' channel excludes Google AI Overviews / AI Mode (grouped under "
    "Organic Search) and undercounts referrer-less Direct AI traffic."
)


class Ga4ApiError(ValueError):
    """Raised when GA4 Admin or Data API returns an error."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(redact_secrets(message))
        self.status_code = status_code


def normalize_ga4_property_resource(ga4_property_id: str) -> str:
    """Ensure GA4 property ID uses `properties/{id}` resource prefix."""
    raw = ga4_property_id.strip()
    if raw.startswith("properties/"):
        return raw
    return f"properties/{raw}"


def classify_ga4_channel(channel_group: str, source_medium: str) -> str:
    """Normalize GA4 channel group, surfacing AI Assistants referrers cleanly."""
    lower_sm = source_medium.lower()
    if channel_group.strip().lower() == "ai assistants":
        return "AI Assistants"
    if any(dom in lower_sm for dom in AI_ASSISTANT_DOMAINS):
        return "AI Assistants"
    return channel_group.strip() or "Unassigned"


async def list_ga4_properties(
    access_token: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[dict[str, str]]:
    """Fetch GA4 properties accessible to the user via `accountSummaries`."""
    ensure_google_https_url(GA4_ADMIN_SUMMARIES_URL)
    async with httpx.AsyncClient(timeout=15.0, transport=transport, verify=True) as client:
        resp = await client.get(
            GA4_ADMIN_SUMMARIES_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if resp.status_code >= 400:
        raise Ga4ApiError(
            f"GA4 accountSummaries failed ({resp.status_code}): {resp.text[:200]}",
            status_code=resp.status_code,
        )
    summaries = resp.json().get("accountSummaries") or []
    properties: list[dict[str, str]] = []
    for account in summaries:
        account_name = str(account.get("displayName", ""))
        for prop in account.get("propertySummaries") or []:
            prop_id = str(prop.get("property", ""))
            if prop_id:
                properties.append(
                    {
                        "ga4_property_id": prop_id,
                        "display_name": str(prop.get("displayName", prop_id)),
                        "account_name": account_name,
                    }
                )
    return properties


async def run_ga4_report(
    access_token: str,
    ga4_property_id: str,
    *,
    start_date: date,
    end_date: date,
    dimensions: list[str] | None = None,
    metrics: list[str] | None = None,
    limit: int = 10000,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Run GA4 `runReport` query for Organic Search, AI Assistants, and landing pages."""
    resource = normalize_ga4_property_resource(ga4_property_id)
    url = f"{GA4_DATA_BASE}/{resource}:runReport"
    ensure_google_https_url(url)

    dims = dimensions or [
        "date",
        "landingPagePlusQueryString",
        "sessionDefaultChannelGroup",
        "sessionSourceMedium",
    ]
    mets = metrics or [
        "sessions",
        "activeUsers",
        "engagementRate",
        "bounceRate",
        "conversions",
    ]

    body = {
        "dateRanges": [
            {"startDate": start_date.isoformat(), "endDate": end_date.isoformat()}
        ],
        "dimensions": [{"name": d} for d in dims],
        "metrics": [{"name": m} for m in mets],
        "limit": str(limit),
    }

    async with httpx.AsyncClient(timeout=20.0, transport=transport, verify=True) as client:
        resp = await client.post(
            url,
            headers={"Authorization": f"Bearer {access_token}"},
            json=body,
        )
    if resp.status_code >= 400:
        raise Ga4ApiError(
            f"GA4 runReport failed ({resp.status_code}): {resp.text[:200]}",
            status_code=resp.status_code,
        )

    raw_json = resp.json()
    dim_headers = [h.get("name", "") for h in (raw_json.get("dimensionHeaders") or [])]
    met_headers = [h.get("name", "") for h in (raw_json.get("metricHeaders") or [])]

    parsed_rows: list[dict[str, Any]] = []
    for row in raw_json.get("rows") or []:
        d_vals = [v.get("value", "") for v in (row.get("dimensionValues") or [])]
        m_vals = [v.get("value", "0") for v in (row.get("metricValues") or [])]
        item: dict[str, Any] = {}
        for k, v in zip(dim_headers, d_vals, strict=False):
            item[k] = v
        for k, v in zip(met_headers, m_vals, strict=False):
            item[k] = float(v) if "." in str(v) else int(v or 0)
        parsed_rows.append(item)

    return {
        "ga4_property_id": resource,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "rows": parsed_rows,
        "caveat": GA4_AI_CHANNEL_CAVEAT,
    }


def _parse_ga4_date(raw: str, fallback: date) -> date:
    s = raw.strip()
    if len(s) == 8 and s.isdigit():
        return date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    try:
        return date.fromisoformat(s)
    except ValueError:
        return fallback


def is_ga4_cache_fresh(
    db: Session,
    property_id: uuid.UUID,
    *,
    ttl_hours: int = GA4_CACHE_TTL_HOURS,
) -> bool:
    """Return True if GA4 cached metrics for `property_id` are within `ttl_hours`."""
    latest = db.scalar(
        select(Ga4MetricDaily.synced_at)
        .where(Ga4MetricDaily.property_id == property_id)
        .order_by(Ga4MetricDaily.synced_at.desc())
        .limit(1)
    )
    if latest is None:
        return False
    aware_latest = latest if latest.tzinfo is not None else latest.replace(tzinfo=UTC)
    return aware_latest >= datetime.now(UTC) - timedelta(hours=ttl_hours)


def persist_ga4_daily_rows(
    db: Session,
    property_id: uuid.UUID,
    rows: list[dict[str, Any]],
    *,
    start_date: date,
    end_date: date,
) -> int:
    """Replace cached GA4 daily rows in `[start_date, end_date]` and insert fresh records."""
    db.execute(
        delete(Ga4MetricDaily).where(
            Ga4MetricDaily.property_id == property_id,
            Ga4MetricDaily.metric_date >= start_date,
            Ga4MetricDaily.metric_date <= end_date,
        )
    )
    now = datetime.now(UTC)
    dedup: dict[tuple[date, str, str, str], Ga4MetricDaily] = {}

    for row in rows:
        metric_dt = _parse_ga4_date(str(row.get("date", "")), end_date)
        raw_page = str(
            row.get("landingPagePlusQueryString") or row.get("landingPage") or "/"
        ).split("?", 1)[0][:1024]
        raw_channel = str(row.get("sessionDefaultChannelGroup") or "Unassigned")
        source_medium = str(row.get("sessionSourceMedium") or "")[:128]
        channel_group = classify_ga4_channel(raw_channel, source_medium)[:64]

        key = (metric_dt, raw_page, channel_group, source_medium)
        sessions = int(float(row.get("sessions") or 0))
        users = int(float(row.get("activeUsers") or row.get("users") or 0))
        engagement = float(row.get("engagementRate") or 0.0)
        bounce = float(row.get("bounceRate") or 0.0)
        conversions = int(float(row.get("conversions") or 0))

        dedup[key] = Ga4MetricDaily(
            property_id=property_id,
            metric_date=metric_dt,
            landing_page=raw_page,
            channel_group=channel_group,
            source_medium=source_medium,
            sessions=sessions,
            users=users,
            engagement_rate=engagement,
            bounce_rate=bounce,
            conversions=conversions,
            synced_at=now,
        )

    for obj in dedup.values():
        db.add(obj)
    db.commit()
    return len(dedup)


def _normalize_path(url_or_path: str) -> str:
    parsed = urlparse(url_or_path.strip())
    path = parsed.path or url_or_path.strip()
    if not path.startswith("/"):
        path = f"/{path}"
    return path.rstrip("/") or "/"


def build_landing_page_correlation(
    db: Session,
    property_id: uuid.UUID,
    *,
    days: int = 28,
) -> list[dict[str, Any]]:
    """Join GA4 sessions/conversions, GSC clicks/impressions, and latest 4-pillar scores."""
    end_dt = datetime.now(UTC).date()
    start_dt = end_dt - timedelta(days=days)

    ga4_rows = db.scalars(
        select(Ga4MetricDaily).where(
            Ga4MetricDaily.property_id == property_id,
            Ga4MetricDaily.metric_date >= start_dt,
            Ga4MetricDaily.metric_date <= end_dt,
        )
    ).all()

    gsc_rows = db.scalars(
        select(GscMetricDaily).where(
            GscMetricDaily.property_id == property_id,
            GscMetricDaily.metric_date >= start_dt,
            GscMetricDaily.metric_date <= end_dt,
        )
    ).all()

    latest_audit = db.scalar(
        select(AuditRun)
        .where(AuditRun.property_id == property_id, AuditRun.status == "completed")
        .order_by(AuditRun.completed_at.desc())
        .limit(1)
    )
    crawled_pages = (
        db.scalars(
            select(CrawledPage).where(CrawledPage.audit_run_id == latest_audit.id)
        ).all()
        if latest_audit is not None
        else []
    )

    merged: dict[str, dict[str, Any]] = {}

    def _slot(path: str) -> dict[str, Any]:
        if path not in merged:
            merged[path] = {
                "path": path,
                "ga4_sessions": 0,
                "ga4_ai_sessions": 0,
                "ga4_conversions": 0,
                "gsc_clicks": 0,
                "gsc_impressions": 0,
                "seo_score": None,
                "aeo_score": None,
                "geo_score": None,
                "wcag_score": None,
                "_eng_sum": 0.0,
                "_eng_weight": 0,
            }
        return merged[path]

    for g in ga4_rows:
        if not g.landing_page:
            continue
        p = _normalize_path(g.landing_page)
        slot = _slot(p)
        slot["ga4_sessions"] += g.sessions
        if g.channel_group == "AI Assistants":
            slot["ga4_ai_sessions"] += g.sessions
        slot["ga4_conversions"] += g.conversions
        slot["_eng_sum"] += g.engagement_rate * max(1, g.sessions)
        slot["_eng_weight"] += max(1, g.sessions)

    for s in gsc_rows:
        if not s.page_url:
            continue
        p = _normalize_path(s.page_url)
        slot = _slot(p)
        slot["gsc_clicks"] += s.clicks
        slot["gsc_impressions"] += s.impressions

    for cp in crawled_pages:
        p = _normalize_path(cp.url)
        slot = _slot(p)
        slot["seo_score"] = cp.seo_metrics_json.get("score")
        slot["aeo_score"] = cp.aeo_metrics_json.get("score")
        slot["geo_score"] = cp.geo_metrics_json.get("score")
        slot["wcag_score"] = cp.wcag_metrics_json.get("score")

    result: list[dict[str, Any]] = []
    for slot in merged.values():
        w = slot.pop("_eng_weight")
        s_val = slot.pop("_eng_sum")
        slot["ga4_engagement_rate"] = round(s_val / w, 4) if w else None
        result.append(slot)

    result.sort(
        key=lambda item: (
            -(item["ga4_sessions"] + item["gsc_clicks"]),
            item["path"],
        )
    )
    return result[:100]
