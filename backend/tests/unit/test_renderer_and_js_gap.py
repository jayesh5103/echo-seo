"""Unit tests for SPA shell detection, js_gap comparison, and Playwright renderer."""

from __future__ import annotations

import socket
import sys
import types
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest

from app.services.crawler.renderer import compute_js_gap, is_spa_shell, render_page


def test_is_spa_shell_distinguishes_hydration_shells_from_ssr() -> None:
    """Empty React/Next shells trigger SPA detection; rich SSR pages do not."""
    spa = '<html><body><div id="root"></div><script src="/app.js"></script></body></html>'
    ssr = (
        "<html><body><h1>EchoSEO Platform</h1>"
        + ("<p>Search intelligence for SEO, AEO, GEO, and WCAG 2.2 accessibility. </p>" * 25)
        + "</body></html>"
    )
    assert is_spa_shell(spa) is True
    assert is_spa_shell(ssr) is False


def test_compute_js_gap_detects_missing_content_canonical_h1_and_schema() -> None:
    """Pure js_gap function surfaces words, H1, canonical, robots, and JSON-LD changes."""
    raw = """
    <html>
      <head>
        <title>Loading...</title>
        <link rel="canonical" href="https://example.com/old" />
        <meta name="robots" content="noindex" />
      </head>
      <body><div id="root"></div></body>
    </html>
    """
    rendered = (
        """
    <html>
      <head>
        <title>EchoSEO Guide</title>
        <link rel="canonical" href="https://example.com/guide" />
        <meta name="robots" content="index,follow" />
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"Article"}</script>
      </head>
      <body>
        <h1>Complete AEO &amp; GEO Guide</h1>
        """
        + ("<p>Direct answer content rendered exclusively on client side. </p>" * 12)
        + """
        <a href="/a">A</a><a href="/b">B</a><a href="/c">C</a>
        <a href="/d">D</a><a href="/e">E</a><a href="/f">F</a>
      </body>
    </html>
    """
    )

    gap = compute_js_gap(raw, rendered)
    assert gap.significant is True
    assert gap.title_changed is True
    assert gap.canonical_changed is True
    assert gap.meta_robots_changed is True
    assert gap.h1_only_rendered is True
    assert gap.schema_types_only_rendered == ["Article"]
    assert gap.words_only_rendered > 60
    assert gap.links_only_rendered == 6
    assert len(gap.reasons) >= 5


async def test_render_page_raw_mode_skips_browser_for_ssr(monkeypatch: pytest.MonkeyPatch) -> None:
    """Auto mode stays on fast raw HTTP path for non-SPA SSR HTML."""

    def fake_dns(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)

    ssr_html = (
        "<html><head><title>SSR Blog</title></head><body><h1>SSR</h1>"
        + ("<p>Detailed guide about Core Web Vitals INP and WCAG 2.2 AA. </p>" * 20)
        + "</body></html>"
    )
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=ssr_html))

    res = await render_page("https://example.com/blog", mode="auto", transport=transport)
    assert res.error is None
    assert res.mode_used == "raw"
    assert res.is_spa is False
    assert res.status_code == 200

    # Identical HTML produces non-significant js_gap
    no_gap = compute_js_gap(ssr_html, ssr_html)
    assert no_gap.significant is False
    assert no_gap.reasons == []


async def test_render_page_playwright_pipeline_with_ssrf_route_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mocked Playwright path verifies SSRF route guard, screenshots, and js_gap."""

    def fake_dns(
        host: str, port: int, type: int = 0
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        if "internal" in host:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.2", port))]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)

    raw_html = '<html><body><div id="root"></div><script src="/app.js"></script></body></html>'
    rendered_html = (
        "<html><head><title>Rendered SPA</title></head><body><h1>Loaded Title</h1>"
        + ("<p>Hydrated SEO and WCAG content rendered in Chromium. </p>" * 25)
        + "</body></html>"
    )
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=raw_html))

    route_callbacks: list[Any] = []
    aborted_urls: list[str] = []
    continued_urls: list[str] = []

    class FakePage:
        url = "https://example.com/"

        class accessibility:  # noqa: N801
            @staticmethod
            async def snapshot() -> dict[str, Any]:
                return {"role": "RootWebArea", "name": "Rendered SPA"}

        def on(self, _event: str, _cb: Any) -> None:
            return None

        async def goto(self, _url: str, **_kwargs: Any) -> None:
            return None

        async def content(self) -> str:
            return rendered_html

        async def evaluate(self, _script: str) -> dict[str, Any]:
            return {
                "smallTargets": [],
                "totalInteractiveChecked": 4,
                "hasHorizontalOverflow": False,
            }

        async def set_viewport_size(self, _size: dict[str, int]) -> None:
            return None

        async def screenshot(self, path: str, **_kwargs: Any) -> None:
            Path(path).write_bytes(b"PNG")

    class FakeContext:
        async def route(self, _pattern: str, cb: Any) -> None:
            route_callbacks.append(cb)

        async def new_page(self) -> FakePage:
            return FakePage()

    class FakeBrowser:
        async def new_context(self, **_kwargs: Any) -> FakeContext:
            return FakeContext()

        async def close(self) -> None:
            return None

    class FakePlaywrightCM:
        async def __aenter__(self) -> Any:
            chromium = types.SimpleNamespace(launch=AsyncMock(return_value=FakeBrowser()))
            return types.SimpleNamespace(chromium=chromium)

        async def __aexit__(self, *_args: Any) -> None:
            return None

    fake_mod = types.ModuleType("playwright.async_api")
    fake_mod.async_playwright = lambda: FakePlaywrightCM()  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "playwright.async_api", fake_mod)

    res = await render_page(
        "https://example.com/",
        mode="auto",
        artifacts_dir=tmp_path,
        capture_screenshots=True,
        transport=transport,
    )
    assert res.mode_used == "rendered"
    assert res.is_spa is True
    assert res.js_gap is not None
    assert res.js_gap.significant is True
    assert res.accessibility_tree == {"role": "RootWebArea", "name": "Rendered SPA"}
    assert res.desktop_screenshot_path is not None
    assert res.mobile_screenshot_path is not None

    # Exercise SSRF route guard callback directly
    assert len(route_callbacks) == 1
    cb = route_callbacks[0]

    class FakeRoute:
        def __init__(self, target_url: str) -> None:
            self.request = types.SimpleNamespace(url=target_url)

        async def abort(self, _reason: str) -> None:
            aborted_urls.append(self.request.url)

        async def continue_(self) -> None:
            continued_urls.append(self.request.url)

    await cb(FakeRoute("https://internal.example.com/secret"))
    await cb(FakeRoute("https://cdn.example.com/app.js"))
    assert aborted_urls == ["https://internal.example.com/secret"]
    assert continued_urls == ["https://cdn.example.com/app.js"]
