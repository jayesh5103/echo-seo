"""XML, Gzip, RSS, and Atom sitemap discovery and validation."""

from __future__ import annotations

import gzip
import re
from dataclasses import dataclass, field
from urllib.parse import urlparse, urlunparse

import httpx
from lxml import etree

from app.core.url_safety import URLSafetyError, validate_url_syntax
from app.services.crawler.fetcher import safe_fetch

COMMON_SITEMAP_PATHS = (
    "/sitemap.xml",
    "/sitemap_index.xml",
    "/sitemap-index.xml",
    "/wp-sitemap.xml",
)
MAX_SITEMAP_BYTES = 50 * 1024 * 1024
MAX_LOC_CHARS = 2048
_GZIP_MAGIC = b"\x1f\x8b"
_W3C_DATE_RE = re.compile(
    r"^\d{4}(?:-\d{2}(?:-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2}))?)?)?$"
)
_SECRET_QUERY_RE = re.compile(
    r"(?:^|&)(token|secret|passw|signature|sig|auth|session|sessid|jwt|api[_-]?key)=[^&]*",
    re.IGNORECASE,
)


@dataclass
class SitemapReport:
    """Structured discovery and validation output for a single sitemap or index."""

    url: str
    kind: str  # "urlset" | "sitemapindex" | "rss" | "feed" | "invalid"
    status_code: int | None = None
    gzipped: bool = False
    url_count: int = 0
    unique_count: int = 0
    duplicate_count: int = 0
    invalid_loc_count: int = 0
    invalid_lastmod_count: int = 0
    off_host_count: int = 0
    child_sitemaps: list[str] = field(default_factory=list)
    sample_urls: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _strip_bom_bytes(raw: bytes) -> bytes:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:]
    return raw


def _inflate_if_gzip(raw: bytes) -> tuple[bytes, bool]:
    if not raw.startswith(_GZIP_MAGIC):
        return raw, False
    decompressed = gzip.decompress(raw)
    if len(decompressed) > MAX_SITEMAP_BYTES:
        raise ValueError("Decompressed sitemap exceeds 50 MiB limit")
    return decompressed, True


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1].lower()
    return tag.lower()


def _redact_secret_query(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.query:
        return url
    redacted_q = _SECRET_QUERY_RE.sub(
        lambda m: f"{'&' if m.group(0).startswith('&') else ''}{m.group(1)}=REDACTED",
        parsed.query,
    )
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", redacted_q, ""))


def parse_sitemap_bytes(
    raw_bytes: bytes,
    sitemap_url: str,
    *,
    expected_host: str | None = None,
    sample_limit: int = 25,
) -> SitemapReport:
    """Parse XML/Gzip/RSS/Atom sitemap bytes deterministically."""
    report = SitemapReport(url=sitemap_url, kind="invalid")
    try:
        payload, is_gz = _inflate_if_gzip(raw_bytes)
        report.gzipped = is_gz
        payload = _strip_bom_bytes(payload)
    except (OSError, ValueError, EOFError) as exc:
        report.errors.append(f"Decompression error: {exc}")
        return report

    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=False)
        root = etree.fromstring(payload, parser=parser)
    except etree.XMLSyntaxError as exc:
        report.errors.append(f"Malformed XML: {exc}")
        return report

    root_kind = _local_name(root.tag)
    if root_kind not in ("urlset", "sitemapindex", "rss", "feed"):
        report.errors.append(f"Unsupported root element <{root_kind}>")
        return report

    report.kind = root_kind
    seen_urls: set[str] = set()

    if root_kind == "sitemapindex":
        for child in root:
            if _local_name(child.tag) != "sitemap":
                continue
            for sub in child:
                if _local_name(sub.tag) == "loc" and sub.text:
                    loc = sub.text.strip()
                    report.url_count += 1
                    try:
                        validate_url_syntax(loc)
                        report.child_sitemaps.append(loc)
                        report.unique_count += 1
                    except URLSafetyError:
                        report.invalid_loc_count += 1
        return report

    entry_tag = {"urlset": "url", "rss": "item", "feed": "entry"}[root_kind]
    for entry in root.iter():
        if _local_name(entry.tag) != entry_tag:
            continue
        loc_val: str | None = None
        lastmod_val: str | None = None

        for child in entry:
            cname = _local_name(child.tag)
            if cname == "loc" and child.text:
                loc_val = child.text.strip()
            elif cname == "link":
                href = child.get("href")
                loc_val = href.strip() if href else (child.text.strip() if child.text else loc_val)
            elif cname in ("lastmod", "updated", "pubdate") and child.text:
                lastmod_val = child.text.strip()

        if not loc_val:
            report.invalid_loc_count += 1
            continue

        report.url_count += 1
        if len(loc_val) > MAX_LOC_CHARS:
            report.invalid_loc_count += 1
            continue

        try:
            clean_url = validate_url_syntax(loc_val)
        except URLSafetyError:
            report.invalid_loc_count += 1
            continue

        if expected_host and (urlparse(clean_url).hostname or "").lower() != expected_host.lower():
            report.off_host_count += 1

        if lastmod_val and root_kind == "urlset" and not _W3C_DATE_RE.match(lastmod_val):
            report.invalid_lastmod_count += 1

        if clean_url in seen_urls:
            report.duplicate_count += 1
        else:
            seen_urls.add(clean_url)
            report.unique_count += 1
            if len(report.sample_urls) < sample_limit:
                report.sample_urls.append(_redact_secret_query(clean_url))

    return report


async def discover_sitemaps(
    origin_url: str,
    *,
    robots_sitemaps: list[str] | None = None,
    max_children: int = 20,
    allow_local: bool = False,
    local_targets: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[SitemapReport]:
    """Discover and validate sitemaps from robots.txt declarations and common fallback paths."""
    parsed = urlparse(origin_url)
    expected_host = (parsed.hostname or "").lower()
    candidates: list[str] = []
    seen: set[str] = set()

    for sm in robots_sitemaps or []:
        if sm not in seen:
            seen.add(sm)
            candidates.append(sm)

    for path in COMMON_SITEMAP_PATHS:
        candidate = urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))
        if candidate not in seen:
            seen.add(candidate)
            candidates.append(candidate)

    reports: list[SitemapReport] = []
    fetched_children = 0

    for sm_url in candidates:
        res = await safe_fetch(
            sm_url,
            max_bytes=MAX_SITEMAP_BYTES,
            allow_local=allow_local,
            local_targets=local_targets,
            transport=transport,
        )
        if res.error or res.status_code is None or res.status_code >= 400:
            continue
        parsed_report = parse_sitemap_bytes(
            res.content_bytes, sm_url, expected_host=expected_host
        )
        parsed_report.status_code = res.status_code
        reports.append(parsed_report)

        if parsed_report.kind == "sitemapindex":
            for child_url in parsed_report.child_sitemaps:
                if fetched_children >= max_children:
                    break
                if child_url in seen:
                    continue
                seen.add(child_url)
                fetched_children += 1
                child_res = await safe_fetch(
                    child_url,
                    max_bytes=MAX_SITEMAP_BYTES,
                    allow_local=False,
                    transport=transport,
                )
                if child_res.error or child_res.status_code is None or child_res.status_code >= 400:
                    continue
                child_rep = parse_sitemap_bytes(
                    child_res.content_bytes, child_url, expected_host=expected_host
                )
                child_rep.status_code = child_res.status_code
                reports.append(child_rep)

    return reports
