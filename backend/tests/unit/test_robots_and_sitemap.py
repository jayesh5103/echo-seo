"""Unit tests for RFC 9309 robots.txt parsing and XML/Gzip sitemap parsing."""

from __future__ import annotations

import gzip
import socket

import httpx
import pytest

from app.services.crawler.robots import fetch_robots_policy, parse_robots_txt
from app.services.crawler.sitemap import discover_sitemaps, parse_sitemap_bytes


def test_robots_longest_match_and_ai_bot_groups() -> None:
    """robots.txt parser matches longest paths, Allow overrides, and sitemaps."""
    raw = """\ufeff
User-agent: *
Disallow: /admin/
Allow: /admin/public/
Disallow: /private/*.pdf$

User-agent: OAI-SearchBot
Allow: /

User-agent: GPTBot
Disallow: /

Sitemap: https://example.com/sitemap.xml
"""
    policy = parse_robots_txt(raw)
    assert policy.status == "ok"
    assert policy.sitemaps == ["https://example.com/sitemap.xml"]
    assert policy.disallow_all_wildcard is False
    assert policy.is_allowed("Googlebot", "/") is True
    assert policy.is_allowed("Googlebot", "/admin/users") is False
    assert policy.is_allowed("Googlebot", "/admin/public/guide") is True
    assert policy.is_allowed("Googlebot", "/private/report.pdf") is False
    assert policy.is_allowed("OAI-SearchBot", "/admin/users") is True
    assert policy.is_allowed("GPTBot", "/") is False


def test_robots_429_is_inconclusive_and_404_allows() -> None:
    """429/5xx robots responses return None for is_allowed; 404 permits crawling."""

    def fake_dns(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    transport_429 = httpx.MockTransport(lambda req: httpx.Response(429, text="Rate limited"))
    transport_404 = httpx.MockTransport(lambda req: httpx.Response(404, text="Not found"))

    import asyncio

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(socket, "getaddrinfo", fake_dns)
        pol_429 = asyncio.run(fetch_robots_policy("https://example.com", transport=transport_429))
        pol_404 = asyncio.run(fetch_robots_policy("https://example.com", transport=transport_404))

    assert pol_429.status == "inconclusive"
    assert pol_429.is_allowed("Googlebot", "/") is None
    assert pol_404.status == "unavailable_4xx"
    assert pol_404.is_allowed("Googlebot", "/") is True


def test_parse_gzip_bom_sitemap_with_duplicates_and_secret_redaction() -> None:
    """Gzipped UTF-8 BOM urlset parses cleanly, counts duplicates, and redacts secret params."""
    xml = """\ufeff<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://example.com/</loc><lastmod>2026-12-01</lastmod></url>
  <url><loc>https://example.com/</loc><lastmod>bad-date</lastmod></url>
  <url><loc>https://example.com/reset?token=supersecret123&amp;page=1</loc></url>
  <url><loc>https://other.example.com/guest</loc></url>
</urlset>""".encode("utf-8")
    gz = gzip.compress(xml)

    report = parse_sitemap_bytes(
        gz, "https://example.com/sitemap.xml.gz", expected_host="example.com"
    )
    assert report.kind == "urlset"
    assert report.gzipped is True
    assert report.url_count == 4
    assert report.unique_count == 3
    assert report.duplicate_count == 1
    assert report.invalid_lastmod_count == 1
    assert report.off_host_count == 1
    assert "token=REDACTED" in report.sample_urls[1]
    assert "supersecret123" not in report.sample_urls[1]


def test_discover_sitemaps_expands_sitemap_index(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sitemap index discovery expands one level to child urlsets."""

    def fake_dns(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)

    index_xml = """<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap><loc>https://example.com/blog-sitemap.xml</loc></sitemap>
</sitemapindex>"""
    child_xml = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://example.com/blog/aeo-guide</loc></url>
</urlset>"""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/custom-index.xml":
            return httpx.Response(200, text=index_xml)
        if request.url.path == "/blog-sitemap.xml":
            return httpx.Response(200, text=child_xml)
        return httpx.Response(404)

    import asyncio

    reports = asyncio.run(
        discover_sitemaps(
            "https://example.com",
            robots_sitemaps=["https://example.com/custom-index.xml"],
            transport=httpx.MockTransport(handler),
        )
    )
    assert len(reports) == 2
    assert reports[0].kind == "sitemapindex"
    assert reports[1].kind == "urlset"
    assert reports[1].sample_urls == ["https://example.com/blog/aeo-guide"]
