"""SSRF-safe async HTTP fetcher with bounded byte reading and hop validation."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse

import httpx

from app.core.url_safety import (
    DEFAULT_USER_AGENT,
    URLSafetyError,
    ValidatedTarget,
    is_same_origin,
    validate_url_strict,
)

MAX_PAGE_BYTES = 10 * 1024 * 1024  # 10 MiB safety cap per fetch
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_WAF_STATUSES = frozenset({403, 429, 503})
_WAF_MARKERS = (
    "cf-browser-verification",
    "attention required! | cloudflare",
    "just a moment...",
    "ddos-guard",
    "incapsula",
    "datadome",
    "access denied |",
)


@dataclass(frozen=True)
class RedirectHop:
    """Metadata for one HTTP redirect hop."""

    url: str
    status_code: int
    location: str


@dataclass
class FetchResult:
    """Result of an SSRF-verified bounded HTTP fetch."""

    requested_url: str
    final_url: str
    status_code: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    raw_cookies: list[str] = field(default_factory=list)
    content_bytes: bytes = b""
    text: str = ""
    too_large: bool = False
    redirect_chain: list[RedirectHop] = field(default_factory=list)
    ttfb_ms: int | None = None
    fetch_duration_ms: int | None = None
    waf_suspected: bool = False
    error: str | None = None


def decode_body(raw: bytes, content_type: str = "") -> str:
    """Decode raw HTML/XML/text bytes safely, honoring charset hints with UTF-8 fallback."""
    charset = "utf-8"
    lower_ct = content_type.lower()
    if "charset=" in lower_ct:
        part = lower_ct.split("charset=", 1)[1].split(";", 1)[0].strip().strip("\"'")
        if part:
            charset = part
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def _detect_waf(status_code: int, headers: dict[str, str], text_sample: str) -> bool:
    if status_code not in _WAF_STATUSES:
        return False
    lower_headers = {k.lower(): v.lower() for k, v in headers.items()}
    if "cf-mitigated" in lower_headers:
        return True
    lower_body = text_sample[:8192].lower()
    return any(marker in lower_body for marker in _WAF_MARKERS)


def _pinned_request_url(target: ValidatedTarget) -> tuple[str, dict[str, str], dict[str, Any]]:
    """Build IP-pinned URL + Host header + TLS SNI extension."""
    parsed = urlparse(target.url)
    ip_host = f"[{target.pinned_ip}]" if ":" in target.pinned_ip else target.pinned_ip
    default_port = 443 if target.scheme == "https" else 80
    ip_netloc = ip_host if target.port == default_port else f"{ip_host}:{target.port}"
    pinned_url = urlunparse((target.scheme, ip_netloc, parsed.path or "/", "", parsed.query, ""))
    host_header = (
        target.hostname if target.port == default_port else f"{target.hostname}:{target.port}"
    )
    extensions: dict[str, Any] = {}
    if target.scheme == "https":
        extensions["sni_hostname"] = target.hostname
    return pinned_url, {"Host": host_header}, extensions


async def safe_fetch(
    url: str,
    *,
    timeout: float = 15.0,
    max_redirects: int = 5,
    max_bytes: int = MAX_PAGE_BYTES,
    user_agent: str = DEFAULT_USER_AGENT,
    extra_headers: dict[str, str] | None = None,
    allow_local: bool = False,
    local_targets: str | None = None,
    pin_ip: bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FetchResult:
    """Fetch a URL safely with per-hop SSRF validation, TLS verification, and bounded body read.

    Note: `Accept-Language` is intentionally omitted so multi-locale sites return
    their canonical default rather than a geo-biased redirect.
    """
    started = time.monotonic()
    current_url = url
    redirect_chain: list[RedirectHop] = []

    base_headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    }

    try:
        async with httpx.AsyncClient(
            verify=True,
            follow_redirects=False,
            timeout=httpx.Timeout(timeout),
            transport=transport,
        ) as client:
            for hop_index in range(max_redirects + 1):
                hop_allow_local = allow_local and hop_index == 0
                target = validate_url_strict(
                    current_url,
                    allow_local=hop_allow_local,
                    local_targets=local_targets,
                )

                req_headers = dict(base_headers)
                if extra_headers and is_same_origin(target.url, url):
                    req_headers.update(extra_headers)

                if pin_ip and transport is None:
                    req_url, host_hdr, extensions = _pinned_request_url(target)
                    req_headers.update(host_hdr)
                else:
                    req_url, extensions = target.url, {}

                req_start = time.monotonic()
                async with client.stream(
                    "GET", req_url, headers=req_headers, extensions=extensions
                ) as response:
                    ttfb_ms = int(round((time.monotonic() - req_start) * 1000))
                    resp_headers = {k.lower(): v for k, v in response.headers.items()}
                    raw_cookies = response.headers.get_list("set-cookie")

                    if response.status_code in _REDIRECT_STATUSES and "location" in resp_headers:
                        location = resp_headers["location"].strip()
                        next_url = urljoin(target.url, location)
                        redirect_chain.append(
                            RedirectHop(
                                url=target.url,
                                status_code=response.status_code,
                                location=next_url,
                            )
                        )
                        if hop_index == max_redirects:
                            return FetchResult(
                                requested_url=url,
                                final_url=target.url,
                                status_code=response.status_code,
                                headers=resp_headers,
                                redirect_chain=redirect_chain,
                                fetch_duration_ms=int(round((time.monotonic() - started) * 1000)),
                                error=f"Exceeded maximum redirects ({max_redirects})",
                            )
                        current_url = next_url
                        continue

                    chunks: list[bytes] = []
                    total_read = 0
                    too_large = False
                    async for chunk in response.aiter_bytes():
                        remaining = max_bytes - total_read
                        if remaining <= 0:
                            too_large = True
                            break
                        if len(chunk) > remaining:
                            chunks.append(chunk[:remaining])
                            total_read += remaining
                            too_large = True
                            break
                        chunks.append(chunk)
                        total_read += len(chunk)

                    raw_bytes = b"".join(chunks)
                    content_type = resp_headers.get("content-type", "")
                    decoded = (
                        decode_body(raw_bytes, content_type)
                        if "gzip" not in content_type and not raw_bytes.startswith(b"\x1f\x8b")
                        else ""
                    )
                    waf_suspected = _detect_waf(response.status_code, resp_headers, decoded)

                    return FetchResult(
                        requested_url=url,
                        final_url=target.url,
                        status_code=response.status_code,
                        headers=resp_headers,
                        raw_cookies=raw_cookies,
                        content_bytes=raw_bytes,
                        text=decoded,
                        too_large=too_large,
                        redirect_chain=redirect_chain,
                        ttfb_ms=ttfb_ms,
                        fetch_duration_ms=int(round((time.monotonic() - started) * 1000)),
                        waf_suspected=waf_suspected,
                    )
    except URLSafetyError as exc:
        return FetchResult(
            requested_url=url,
            final_url=current_url,
            redirect_chain=redirect_chain,
            fetch_duration_ms=int(round((time.monotonic() - started) * 1000)),
            error=f"SSRF check rejected URL: {exc}",
        )
    except httpx.HTTPError as exc:
        return FetchResult(
            requested_url=url,
            final_url=current_url,
            redirect_chain=redirect_chain,
            fetch_duration_ms=int(round((time.monotonic() - started) * 1000)),
            error=f"HTTP request failed: {type(exc).__name__}",
        )

    return FetchResult(
        requested_url=url,
        final_url=current_url,
        redirect_chain=redirect_chain,
        fetch_duration_ms=int(round((time.monotonic() - started) * 1000)),
        error="Unexpected redirect loop termination",
    )
