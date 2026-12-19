"""Bounded deterministic BFS crawler for Stage 0 site audits."""

from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

from app.core.url_safety import DEFAULT_USER_AGENT, URLSafetyError, validate_url_syntax
from app.services.crawler.fetcher import safe_fetch
from app.services.crawler.robots import RobotsPolicy, fetch_robots_policy
from app.services.crawler.sitemap import SitemapReport, discover_sitemaps

MAX_PAGES_CEILING = 500
_TRACKING_PARAMS = frozenset(
    {
        "fbclid",
        "gclid",
        "mc_cid",
        "mc_eid",
        "ref",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
    }
)
_NON_HTML_EXTS = frozenset(
    {
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".svg", ".ico", ".bmp",
        ".pdf", ".zip", ".tar", ".gz", ".rar", ".7z", ".mp4", ".mp3", ".webm",
        ".ogg", ".wav", ".woff", ".woff2", ".ttf", ".eot", ".otf", ".css", ".js",
        ".mjs", ".map", ".xml", ".json", ".rss", ".atom", ".vtt", ".srt",
    }
)


@dataclass
class CrawledPageRecord:
    """Captured HTML and metadata for one crawled page."""

    url: str
    url_hash: str
    depth: int
    status_code: int | None
    html: str
    headers: dict[str, str] = field(default_factory=dict)
    error: str | None = None


@dataclass
class CrawlSummary:
    """Complete Stage 0 crawl output passed to parallel 4-pillar engines."""

    start_url: str
    canonical_host: str
    robots_policy: RobotsPolicy
    sitemaps: list[SitemapReport] = field(default_factory=list)
    pages: list[CrawledPageRecord] = field(default_factory=list)
    pages_crawled: int = 0
    errors_count: int = 0
    truncated: bool = False
    truncated_reason: str | None = None
    crawl_complete: bool = True
    crawl_blocked_reason: str | None = None


def _strip_www(host: str) -> str:
    h = host.lower().rstrip(".")
    return h[4:] if h.startswith("www.") else h


def is_same_site_host(candidate_host: str, canonical_host: str) -> bool:
    """Allow exact host match or apex <-> www equivalence only."""
    cand = candidate_host.lower().rstrip(".")
    canon = canonical_host.lower().rstrip(".")
    if not cand or not canon:
        return False
    return cand == canon or _strip_www(cand) == _strip_www(canon)


def normalize_crawl_url(url: str) -> str:
    """Canonicalize URL for deduplication: strip fragments, tracking params, default ports."""
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    port = parsed.port
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None
    netloc = f"[{host}]" if ":" in host else host
    if port:
        netloc = f"{netloc}:{port}"

    params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_PARAMS
    ]
    params.sort()
    query = urlencode(params)
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((scheme, netloc, path, "", query, ""))


def url_hash(url: str) -> str:
    """Return 16-char SHA-256 prefix matching `crawled_pages.url_hash`."""
    return hashlib.sha256(normalize_crawl_url(url).encode("utf-8")).hexdigest()[:16]


def _is_non_html_path(url: str) -> bool:
    path = urlparse(url).path.lower()
    return any(path.endswith(ext) for ext in _NON_HTML_EXTS)


def extract_internal_links(html: str, base_url: str, canonical_host: str) -> list[str]:
    """Extract normalized same-site HTML links from a page."""
    soup = BeautifulSoup(html, "lxml")
    found: list[str] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        raw_href = str(anchor.get("href", "")).strip()
        if not raw_href or raw_href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        joined = urljoin(base_url, raw_href)
        parsed = urlparse(joined)
        if parsed.scheme.lower() not in ("http", "https"):
            continue
        cand_host = (parsed.hostname or "").lower()
        if not is_same_site_host(cand_host, canonical_host):
            continue
        if _is_non_html_path(joined):
            continue
        try:
            validate_url_syntax(joined)
        except URLSafetyError:
            continue
        normalized = normalize_crawl_url(joined)
        if normalized not in seen:
            seen.add(normalized)
            found.append(normalized)
    return found


async def crawl_site(
    start_url: str,
    *,
    max_pages: int = 50,
    max_depth: int = 4,
    allow_local: bool = False,
    local_targets: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> CrawlSummary:
    """Run bounded BFS crawl respecting robots.txt, SSRF rules, and WAF halts."""
    capped_pages = max(1, min(max_pages, MAX_PAGES_CEILING))
    normalized_start = normalize_crawl_url(start_url)
    canonical_host = (urlparse(normalized_start).hostname or "").lower()

    robots = await fetch_robots_policy(
        normalized_start,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )
    if robots.status in ("inconclusive", "unreachable"):
        return CrawlSummary(
            start_url=normalized_start,
            canonical_host=canonical_host,
            robots_policy=robots,
            crawl_complete=False,
            crawl_blocked_reason=f"robots_{robots.status}",
        )
    if robots.disallow_all_wildcard:
        return CrawlSummary(
            start_url=normalized_start,
            canonical_host=canonical_host,
            robots_policy=robots,
            crawl_complete=False,
            crawl_blocked_reason="robots_disallow_all",
        )

    sitemaps = await discover_sitemaps(
        normalized_start,
        robots_sitemaps=robots.sitemaps,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )

    queue: deque[tuple[str, int]] = deque([(normalized_start, 0)])
    enqueued: set[str] = {normalized_start}

    # Seed top sample URLs from discovered sitemaps at depth 1
    for sm in sitemaps:
        for sample_url in sm.sample_urls:
            if not is_same_site_host((urlparse(sample_url).hostname or ""), canonical_host):
                continue
            norm = normalize_crawl_url(sample_url)
            if norm not in enqueued and not _is_non_html_path(norm):
                enqueued.add(norm)
                queue.append((norm, 1))

    pages: list[CrawledPageRecord] = []
    errors_count = 0
    truncated = False
    truncated_reason: str | None = None
    blocked_reason: str | None = None

    while queue:
        if len(pages) >= capped_pages:
            truncated = True
            truncated_reason = "max_pages"
            break

        current_url, depth = queue.popleft()
        path = urlparse(current_url).path or "/"
        allowed = robots.is_allowed(DEFAULT_USER_AGENT, path)
        if allowed is False:
            continue

        res = await safe_fetch(
            current_url,
            allow_local=allow_local,
            local_targets=local_targets,
            transport=transport,
        )

        if res.waf_suspected:
            blocked_reason = "blocked_by_waf"
            truncated = True
            truncated_reason = "blocked_by_waf"
            errors_count += 1
            break

        if res.error or (res.status_code is not None and res.status_code >= 400):
            errors_count += 1

        pages.append(
            CrawledPageRecord(
                url=current_url,
                url_hash=url_hash(current_url),
                depth=depth,
                status_code=res.status_code,
                html=res.text,
                headers=res.headers,
                error=res.error,
            )
        )

        content_type = res.headers.get("content-type", "").lower()
        is_html = not content_type or "html" in content_type or "xhtml" in content_type
        if not res.error and res.status_code == 200 and is_html and depth < max_depth:
            for link in extract_internal_links(res.text, current_url, canonical_host):
                if link not in enqueued:
                    enqueued.add(link)
                    queue.append((link, depth + 1))

    return CrawlSummary(
        start_url=normalized_start,
        canonical_host=canonical_host,
        robots_policy=robots,
        sitemaps=sitemaps,
        pages=pages,
        pages_crawled=len(pages),
        errors_count=errors_count,
        truncated=truncated,
        truncated_reason=truncated_reason,
        crawl_complete=not truncated and blocked_reason is None,
        crawl_blocked_reason=blocked_reason,
    )
