"""Unit tests for the bounded BFS crawler, link extraction, and WAF halts."""

from __future__ import annotations

import socket

import httpx
import pytest

from app.services.crawler.bfs_crawler import (
    crawl_site,
    extract_internal_links,
    is_same_site_host,
    normalize_crawl_url,
    url_hash,
)


def test_url_normalization_and_same_site_matching() -> None:
    """Tracking params and fragments strip cleanly while preserving canonical paths."""
    u1 = normalize_crawl_url("HTTPS://Example.COM:443/blog/?utm_source=x&fbclid=1&b=2&a=1#top")
    u2 = normalize_crawl_url("https://example.com/blog?a=1&b=2")
    assert u1 == u2
    assert url_hash(u1) == url_hash(u2)
    assert len(url_hash(u1)) == 16

    assert is_same_site_host("www.example.com", "example.com") is True
    assert is_same_site_host("blog.example.com", "example.com") is False
    assert is_same_site_host("evil.com", "example.com") is False


def test_extract_internal_links_filters_external_and_assets() -> None:
    """Link extractor keeps same-site HTML pages and drops assets/external domains."""
    html = """
    <html><body>
      <a href="/about">About</a>
      <a href="https://www.example.com/blog/post-1#comments">Post</a>
      <a href="/assets/hero.png">Image</a>
      <a href="/docs/whitepaper.pdf">PDF</a>
      <a href="https://otherdomain.com/ad">External</a>
      <a href="mailto:hi@example.com">Mail</a>
    </body></html>
    """
    links = extract_internal_links(html, "https://example.com/", "example.com")
    assert links == [
        "https://example.com/about",
        "https://www.example.com/blog/post-1",
    ]


async def test_crawl_site_respects_robots_max_pages_and_sitemaps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BFS crawler discovers pages, respects Disallow, and honors max_pages limit."""

    def fake_dns(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)

    pages_map = {
        "/robots.txt": (200, "text/plain", "User-agent: *\nDisallow: /private/\nSitemap: https://example.com/sitemap.xml"),
        "/sitemap.xml": (
            200,
            "application/xml",
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.com/pricing</loc></url></urlset>',
        ),
        "/": (
            200,
            "text/html",
            (
                '<html><body><a href="/about">About</a>'
                '<a href="/private/secret">Secret</a></body></html>'
            ),
        ),
        "/pricing": (200, "text/html", '<html><body><a href="/faq">FAQ</a></body></html>'),
        "/about": (200, "text/html", "<html><body>About us</body></html>"),
        "/faq": (200, "text/html", "<html><body>FAQ</body></html>"),
        "/private/secret": (200, "text/html", "<html><body>Blocked by robots</body></html>"),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        status, ctype, body = pages_map.get(request.url.path, (404, "text/html", "Not Found"))
        return httpx.Response(status, headers={"Content-Type": ctype}, text=body)

    summary = await crawl_site(
        "https://example.com",
        max_pages=3,
        max_depth=3,
        transport=httpx.MockTransport(handler),
    )
    crawled_urls = [p.url for p in summary.pages]
    assert summary.pages_crawled == 3
    assert summary.truncated is True
    assert summary.truncated_reason == "max_pages"
    assert "https://example.com/private/secret" not in crawled_urls
    assert "https://example.com/" in crawled_urls
    assert "https://example.com/pricing" in crawled_urls


async def test_crawl_site_halts_on_robots_429_and_waf(monkeypatch: pytest.MonkeyPatch) -> None:
    """Crawler halts cleanly on inconclusive robots (429) or WAF challenge."""

    def fake_dns(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)

    t_429 = httpx.MockTransport(lambda req: httpx.Response(429, text="Slow down"))
    s_429 = await crawl_site("https://example.com", transport=t_429)
    assert s_429.crawl_complete is False
    assert s_429.crawl_blocked_reason == "robots_inconclusive"

    def waf_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if "sitemap" in request.url.path:
            return httpx.Response(404)
        return httpx.Response(
            403,
            text="<html><title>Attention Required! | Cloudflare</title></html>",
        )

    s_waf = await crawl_site("https://example.com", transport=httpx.MockTransport(waf_handler))
    assert s_waf.crawl_complete is False
    assert s_waf.crawl_blocked_reason == "blocked_by_waf"
    assert s_waf.pages_crawled == 0
