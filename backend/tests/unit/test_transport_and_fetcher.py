"""Unit tests for safe_fetch and transport security header analysis."""

from __future__ import annotations

import socket

import httpx
import pytest

from app.services.crawler.fetcher import safe_fetch
from app.services.engines.transport_engine import analyze_security_headers, run_transport_check


def test_analyze_security_headers_detects_hsts_csp_and_cookie_names_only() -> None:
    """Header analyzer grades HSTS/CSP/XCTO/XFO and reports cookie names without values."""
    headers = {
        "Strict-Transport-Security": "max-age=63072000; includeSubDomains; preload",
        "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=()",
    }
    cookies = ["session_id=SECRET_VALUE_DO_NOT_LEAK; Path=/; HttpOnly"]
    analysis = analyze_security_headers(headers, cookies, is_https=True)

    assert analysis.hsts_preload_ready is True
    assert analysis.csp_present is True
    assert analysis.x_content_type_options_ok is True
    assert analysis.findings == []
    assert analysis.cookie_issues == [
        {"name": "session_id", "issues": ["missing Secure", "missing SameSite"]}
    ]
    assert "SECRET_VALUE_DO_NOT_LEAK" not in str(analysis.cookie_issues)


async def test_safe_fetch_blocks_redirect_to_private_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    """A public URL redirecting to 127.0.0.1 or 169.254.169.254 must be blocked."""

    def fake_dns(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/latest/meta-data/"})

    res = await safe_fetch("https://example.com/", transport=httpx.MockTransport(handler))
    assert res.error is not None
    assert "SSRF" in res.error


async def test_safe_fetch_detects_cloudflare_waf_and_transport_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WAF markers set waf_suspected and transport_check verifies http->https 1-hop."""

    def fake_dns(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)

    def waf_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="<html><title>Just a moment...</title></html>")

    waf_res = await safe_fetch("https://example.com/", transport=httpx.MockTransport(waf_handler))
    assert waf_res.waf_suspected is True

    def redirect_handler(request: httpx.Request) -> httpx.Response:
        if request.url.scheme == "http":
            return httpx.Response(301, headers={"Location": "https://example.com/"})
        return httpx.Response(
            200,
            headers={"X-Content-Type-Options": "nosniff"},
            text="<html><body>ok</body></html>",
        )

    transport_report = await run_transport_check(
        "https://example.com/",
        transport=httpx.MockTransport(redirect_handler),
    )
    assert transport_report["http_to_https"]["redirects_to_https"] is True
    assert transport_report["http_to_https"]["one_hop"] is True
    assert transport_report["headers"]["x_content_type_options_ok"] is True
