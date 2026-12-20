"""Chrome UX Report (CrUX) 25-week historical CWV client (LCP, INP, CLS only)."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.redaction import redact_secrets
from app.services.google.oauth import ensure_google_https_url

CRUX_HISTORY_URL = "https://chromeuxreport.googleapis.com/v1/records:queryHistoryRecord"
CRUX_CWV_METRICS = (
    "largest_contentful_paint",
    "interaction_to_next_paint",
    "cumulative_layout_shift",
)


class CruxApiError(ValueError):
    """Raised when CrUX History API returns an unexpected error."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(redact_secrets(message))
        self.status_code = status_code


def _format_crux_date(date_obj: dict[str, Any] | None) -> str | None:
    if not isinstance(date_obj, dict):
        return None
    y, m, d = date_obj.get("year"), date_obj.get("month"), date_obj.get("day")
    if not (y and m and d):
        return None
    return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"


def _p75_series(metrics: dict[str, Any], name: str) -> list[Any]:
    metric_obj = metrics.get(name) or {}
    ts = metric_obj.get("percentilesTimeseries") or {}
    p75s = ts.get("p75s")
    return list(p75s) if isinstance(p75s, list) else []


def parse_crux_history(data: dict[str, Any], *, target: str) -> dict[str, Any]:
    """Parse CrUX `queryHistoryRecord` response into a 25-week LCP/INP/CLS trend series."""
    record = data.get("record") or {}
    periods = record.get("collectionPeriods") or []
    metrics = record.get("metrics") or {}

    lcp_p75s = _p75_series(metrics, "largest_contentful_paint")
    inp_p75s = _p75_series(metrics, "interaction_to_next_paint")
    cls_p75s = _p75_series(metrics, "cumulative_layout_shift")

    weeks: list[dict[str, Any]] = []
    for idx, period in enumerate(periods):
        lcp_raw = lcp_p75s[idx] if idx < len(lcp_p75s) else None
        inp_raw = inp_p75s[idx] if idx < len(inp_p75s) else None
        cls_raw = cls_p75s[idx] if idx < len(cls_p75s) else None
        weeks.append(
            {
                "first_date": _format_crux_date(period.get("firstDate")),
                "last_date": _format_crux_date(period.get("lastDate")),
                "lcp_ms": float(lcp_raw) if lcp_raw is not None else None,
                "inp_ms": float(inp_raw) if inp_raw is not None else None,
                "cls": round(float(cls_raw), 3) if cls_raw is not None else None,
            }
        )

    latest = weeks[-1] if weeks else None
    return {
        "available": True,
        "target": target,
        "weeks_count": len(weeks),
        "latest": latest,
        "weeks": weeks,
    }


async def query_crux_history(
    *,
    api_key: str,
    origin: str | None = None,
    url: str | None = None,
    form_factor: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Query CrUX 25-week history for an origin or URL (returns calm unavailable on 404)."""
    if not origin and not url:
        raise CruxApiError("Either origin or url is required for CrUX history lookup")

    ensure_google_https_url(CRUX_HISTORY_URL)
    payload: dict[str, Any] = {"metrics": list(CRUX_CWV_METRICS)}
    if origin:
        payload["origin"] = origin
    else:
        payload["url"] = url
    if form_factor:
        payload["formFactor"] = form_factor.upper()

    async with httpx.AsyncClient(timeout=20.0, transport=transport, verify=True) as client:
        resp = await client.post(
            CRUX_HISTORY_URL,
            params={"key": api_key.strip()},
            json=payload,
        )

    target_label = origin or url or ""
    if resp.status_code == 404:
        return {
            "available": False,
            "target": target_label,
            "reason": "Insufficient Chrome UX Report traffic data for this target.",
            "weeks_count": 0,
            "latest": None,
            "weeks": [],
        }
    if resp.status_code >= 400:
        raise CruxApiError(
            f"CrUX history request failed ({resp.status_code}): {resp.text[:200]}",
            status_code=resp.status_code,
        )
    return parse_crux_history(resp.json(), target=target_label)
