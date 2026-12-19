"""Playwright headless renderer, SPA detector, js_gap diff, and WCAG DOM telemetry."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag

from app.core.url_safety import URLSafetyError, validate_url_strict
from app.services.crawler.fetcher import safe_fetch

logger = logging.getLogger(__name__)

JS_GAP_MAX_STR = 240
JS_GAP_MAX_ITEMS = 25
JS_GAP_WORD_SHARE_THRESHOLD = 0.30
JS_GAP_LINK_SHARE_THRESHOLD = 0.30

_WHITESPACE_RE = re.compile(r"\s+")
_SPA_ROOT_IDS = frozenset({"root", "app", "__next", "__nuxt", "svelte", "ember-application"})

_WCAG_DOM_PROBE_JS = """() => {
  const interactiveSelector = [
    'a[href]',
    'button',
    'input:not([type="hidden"])',
    'select',
    'textarea',
    '[role="button"]',
    '[role="link"]',
    '[tabindex]'
  ].join(', ');
  const controls = Array.from(document.querySelectorAll(interactiveSelector)).slice(0, 300);
  const smallTargets = [];
  const comfortableTargets = [];
  for (const el of controls) {
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') continue;
    const rawLabel = el.getAttribute('aria-label') || el.textContent || el.tagName;
    const label = rawLabel.trim().slice(0, 60);
    const entry = {
      tag: el.tagName.toLowerCase(),
      label,
      width: Math.round(rect.width),
      height: Math.round(rect.height)
    };
    if (rect.width < 24 || rect.height < 24) {
      smallTargets.push(entry);
    } else if (rect.width < 44 || rect.height < 44) {
      comfortableTargets.push(entry);
    }
  }

  const textNodes = [];
  const rootEl = document.body || document.documentElement;
  const walker = document.createTreeWalker(rootEl, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode()) && textNodes.length < 200) {
    const text = (node.textContent || '').trim();
    if (!text) continue;
    const el = node.parentElement;
    if (!el) continue;
    const tag = el.tagName.toLowerCase();
    if (['script', 'style', 'noscript', 'template'].includes(tag)) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;
    const style = window.getComputedStyle(el);
    if (
      style.display === 'none' ||
      style.visibility === 'hidden' ||
      style.opacity === '0'
    ) continue;

    // Walk up ancestors to collect background color stack
    const bgStack = [];
    let cur = el;
    while (cur && bgStack.length < 8) {
      const cBg = window.getComputedStyle(cur).backgroundColor;
      if (cBg && cBg !== 'rgba(0, 0, 0, 0)' && cBg !== 'transparent') {
        bgStack.push(cBg);
      }
      cur = cur.parentElement;
    }
    textNodes.push({
      tag,
      text: text.slice(0, 80),
      color: style.color,
      bgStack,
      fontSizePx: parseFloat(style.fontSize) || 16,
      fontWeight: style.fontWeight,
    });
  }

  const hasHorizontalOverflow = document.documentElement.scrollWidth > window.innerWidth + 1;
  return {
    smallTargets: smallTargets.slice(0, 50),
    comfortableTargets: comfortableTargets.slice(0, 50),
    totalInteractiveChecked: controls.length,
    textSamples: textNodes,
    hasHorizontalOverflow,
    viewportWidth: window.innerWidth,
  };
}"""


@dataclass
class PageSnapshotSummary:
    """Extracted structural summary of one HTML string (raw or rendered)."""

    title: str | None
    meta_robots: str | None
    canonical: str | None
    h1: str | None
    word_count: int
    link_count: int
    schema_types: list[str]


@dataclass
class JsGapResult:
    """Delta between raw server-served HTML and Playwright-rendered DOM."""

    raw: PageSnapshotSummary
    rendered: PageSnapshotSummary
    words_only_rendered: int
    words_only_rendered_share: float
    links_only_rendered: int
    links_only_rendered_share: float
    title_changed: bool
    canonical_changed: bool
    meta_robots_changed: bool
    h1_only_rendered: bool
    schema_types_only_rendered: list[str]
    significant: bool
    reasons: list[str] = field(default_factory=list)


@dataclass
class RenderResult:
    """Combined raw + rendered page payload and DOM telemetry."""

    url: str
    final_url: str
    status_code: int | None
    raw_html: str
    rendered_html: str
    mode_used: str  # "raw" | "rendered"
    is_spa: bool
    headers: dict[str, str] = field(default_factory=dict)
    js_gap: JsGapResult | None = None
    accessibility_tree: dict[str, Any] | None = None
    desktop_dom_telemetry: dict[str, Any] | None = None
    mobile_dom_telemetry: dict[str, Any] | None = None
    desktop_screenshot_path: str | None = None
    mobile_screenshot_path: str | None = None
    console_errors: list[str] = field(default_factory=list)
    render_diagnostics: list[str] = field(default_factory=list)
    render_ms: int | None = None
    waf_suspected: bool = False
    error: str | None = None


def _clean_text(value: str | None, limit: int = JS_GAP_MAX_STR) -> str | None:
    if value is None:
        return None
    collapsed = _WHITESPACE_RE.sub(" ", value).strip()
    if not collapsed:
        return None
    return collapsed[:limit]


def _extract_schema_types(soup: BeautifulSoup) -> list[str]:
    import json

    types: list[str] = []
    seen: set[str] = set()
    ld_scripts = soup.find_all(
        "script", attrs={"type": re.compile(r"application/ld\+json", re.I)}
    )
    for script in ld_scripts:
        raw_json = script.string or script.get_text() or ""
        if not raw_json.strip():
            continue
        try:
            parsed = json.loads(raw_json)
        except json.JSONDecodeError:
            continue

        stack: list[Any] = [parsed]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, dict):
                raw_type = item.get("@type")
                if isinstance(raw_type, str) and raw_type not in seen:
                    seen.add(raw_type)
                    types.append(raw_type[:64])
                elif isinstance(raw_type, list):
                    for t in raw_type:
                        if isinstance(t, str) and t not in seen:
                            seen.add(t)
                            types.append(t[:64])
                for val in item.values():
                    if isinstance(val, (dict, list)):
                        stack.append(val)
    return sorted(types)[:JS_GAP_MAX_ITEMS]


def summarize_html_snapshot(html: str) -> PageSnapshotSummary:
    """Summarize title, canonical, robots meta, H1, word count, links, and schema types."""
    soup = BeautifulSoup(html, "lxml")

    title_el = soup.find("title")
    title = _clean_text(title_el.get_text(" ", strip=True)) if title_el else None

    robots_meta = soup.find("meta", attrs={"name": re.compile(r"^robots$", re.I)})
    meta_robots = (
        _clean_text(str(robots_meta.get("content", "")))
        if isinstance(robots_meta, Tag)
        else None
    )

    canonical_el = soup.find("link", attrs={"rel": lambda v: bool(v and "canonical" in v)})
    canonical = (
        _clean_text(str(canonical_el.get("href", "")))
        if isinstance(canonical_el, Tag)
        else None
    )

    h1_el = soup.find("h1")
    h1 = _clean_text(h1_el.get_text(" ", strip=True)) if h1_el else None

    schema_types = _extract_schema_types(soup)
    link_count = len(soup.find_all("a", href=True))

    # Strip non-visible tags before counting visible prose tokens
    body = soup.body or soup
    for tag in body.find_all(["script", "style", "noscript", "template"]):
        tag.decompose()
    visible_text = body.get_text(" ", strip=True)
    word_count = len(visible_text.split()) if visible_text else 0

    return PageSnapshotSummary(
        title=title,
        meta_robots=meta_robots,
        canonical=canonical,
        h1=h1,
        word_count=word_count,
        link_count=link_count,
        schema_types=schema_types,
    )


def is_spa_shell(raw_html: str) -> bool:
    """Heuristic check for whether raw HTML appears to be an unhydrated SPA shell."""
    soup = BeautifulSoup(raw_html, "lxml")
    has_root_mount = any(
        soup.find(attrs={"id": root_id}) is not None for root_id in _SPA_ROOT_IDS
    ) or soup.find("app-root") is not None
    summary = summarize_html_snapshot(raw_html)
    if has_root_mount and summary.word_count < 120:
        return True
    lower = raw_html.lower()
    if "enable javascript to run this app" in lower and summary.word_count < 80:
        return True
    return summary.word_count < 40 and ("<script" in lower)


def compute_js_gap(raw_html: str, rendered_html: str) -> JsGapResult:
    """Compare raw HTTP HTML against post-JS rendered DOM (pure function)."""
    raw_sum = summarize_html_snapshot(raw_html)
    ren_sum = summarize_html_snapshot(rendered_html)

    words_diff = max(0, ren_sum.word_count - raw_sum.word_count)
    words_share = round(words_diff / max(1, ren_sum.word_count), 3) if ren_sum.word_count else 0.0

    links_diff = max(0, ren_sum.link_count - raw_sum.link_count)
    links_share = round(links_diff / max(1, ren_sum.link_count), 3) if ren_sum.link_count else 0.0

    title_changed = (raw_sum.title or "") != (ren_sum.title or "")
    canonical_changed = (raw_sum.canonical or "") != (ren_sum.canonical or "")
    meta_robots_changed = (raw_sum.meta_robots or "").lower() != (ren_sum.meta_robots or "").lower()
    h1_only_rendered = raw_sum.h1 is None and ren_sum.h1 is not None
    schema_only_rendered = [t for t in ren_sum.schema_types if t not in set(raw_sum.schema_types)]

    reasons: list[str] = []
    if words_share >= JS_GAP_WORD_SHARE_THRESHOLD and words_diff >= 40:
        reasons.append(
            f"{int(words_share * 100)}% of rendered words ({words_diff} words) require JavaScript"
        )
    if links_share >= JS_GAP_LINK_SHARE_THRESHOLD and links_diff >= 5:
        reasons.append(f"{links_diff} navigation/internal links appear only after JS execution")
    if canonical_changed:
        reasons.append("Canonical tag differs between raw HTML and JS-rendered DOM")
    if meta_robots_changed:
        reasons.append("Meta robots directive changed after JS execution")
    if title_changed:
        reasons.append("Title tag changed after JS execution")
    if h1_only_rendered:
        reasons.append("Primary H1 heading is injected via JavaScript only")
    if schema_only_rendered:
        reasons.append(f"JSON-LD types injected only via JS: {', '.join(schema_only_rendered)}")

    return JsGapResult(
        raw=raw_sum,
        rendered=ren_sum,
        words_only_rendered=words_diff,
        words_only_rendered_share=words_share,
        links_only_rendered=links_diff,
        links_only_rendered_share=links_share,
        title_changed=title_changed,
        canonical_changed=canonical_changed,
        meta_robots_changed=meta_robots_changed,
        h1_only_rendered=h1_only_rendered,
        schema_types_only_rendered=schema_only_rendered,
        significant=bool(reasons),
        reasons=reasons,
    )


async def render_page(
    url: str,
    *,
    mode: str = "auto",
    timeout_ms: int = 20_000,
    artifacts_dir: Path | None = None,
    capture_screenshots: bool = False,
    allow_local: bool = False,
    local_targets: str | None = None,
    transport: Any | None = None,
) -> RenderResult:
    """Fetch raw HTML and optionally render via Playwright Chromium with SSRF route guard."""
    raw_res = await safe_fetch(
        url, allow_local=allow_local, local_targets=local_targets, transport=transport
    )
    if raw_res.error or raw_res.status_code is None:
        return RenderResult(
            url=url,
            final_url=raw_res.final_url,
            status_code=raw_res.status_code,
            raw_html=raw_res.text,
            rendered_html=raw_res.text,
            mode_used="raw",
            is_spa=False,
            headers=raw_res.headers,
            waf_suspected=raw_res.waf_suspected,
            error=raw_res.error or "Failed to fetch page",
        )

    spa_detected = is_spa_shell(raw_res.text)
    should_render = mode == "always" or (mode == "auto" and spa_detected)
    if not should_render or raw_res.waf_suspected:
        return RenderResult(
            url=url,
            final_url=raw_res.final_url,
            status_code=raw_res.status_code,
            raw_html=raw_res.text,
            rendered_html=raw_res.text,
            mode_used="raw",
            is_spa=spa_detected,
            headers=raw_res.headers,
            waf_suspected=raw_res.waf_suspected,
        )

    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return RenderResult(
            url=url,
            final_url=raw_res.final_url,
            status_code=raw_res.status_code,
            raw_html=raw_res.text,
            rendered_html=raw_res.text,
            mode_used="raw",
            is_spa=spa_detected,
            headers=raw_res.headers,
            render_diagnostics=["Playwright Python package unavailable; fell back to raw HTML"],
        )

    started = time.monotonic()
    console_errors: list[str] = []
    diagnostics: list[str] = []
    desktop_shot: str | None = None
    mobile_shot: str | None = None
    a11y_tree: dict[str, Any] | None = None
    desktop_telemetry: dict[str, Any] | None = None
    mobile_telemetry: dict[str, Any] | None = None
    rendered_html = raw_res.text
    final_rendered_url = raw_res.final_url

    try:
        validate_url_strict(raw_res.final_url, allow_local=allow_local, local_targets=local_targets)
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                context = await browser.new_context(viewport={"width": 1440, "height": 900})

                async def _ssrf_route_guard(route: Any) -> None:
                    req_url = route.request.url
                    parsed = urlparse(req_url)
                    if parsed.scheme in ("data", "blob"):
                        await route.continue_()
                        return
                    try:
                        validate_url_strict(
                            req_url,
                            allow_local=allow_local and req_url == raw_res.final_url,
                            local_targets=local_targets,
                        )
                    except URLSafetyError:
                        await route.abort("accessdenied")
                        return
                    await route.continue_()

                await context.route("**/*", _ssrf_route_guard)
                page = await context.new_page()
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text[:240])
                    if msg.type == "error" and len(console_errors) < 25
                    else None,
                )
                await page.goto(raw_res.final_url, wait_until="networkidle", timeout=timeout_ms)
                final_rendered_url = page.url
                rendered_html = await page.content()

                # Accessibility tree snapshot (API varies subtly across Playwright versions)
                a11y = getattr(page, "accessibility", None)
                if a11y is not None:
                    a11y_tree = await a11y.snapshot()

                desktop_telemetry = await page.evaluate(_WCAG_DOM_PROBE_JS)
                if capture_screenshots and artifacts_dir is not None:
                    artifacts_dir.mkdir(parents=True, exist_ok=True)
                    d_path = artifacts_dir / "desktop_atf.png"
                    await page.screenshot(path=str(d_path), full_page=False)
                    desktop_shot = str(d_path)

                # Mobile viewport check (375x812) for WCAG touch targets & overflow
                await page.set_viewport_size({"width": 375, "height": 812})
                mobile_telemetry = await page.evaluate(_WCAG_DOM_PROBE_JS)
                if capture_screenshots and artifacts_dir is not None:
                    m_path = artifacts_dir / "mobile_atf.png"
                    await page.screenshot(path=str(m_path), full_page=False)
                    mobile_shot = str(m_path)
            finally:
                await browser.close()
    except Exception as exc:  # pragma: no cover - fallback when Chromium binary absent
        diagnostics.append(f"Chromium render unavailable ({type(exc).__name__}); used raw HTML")
        logger.warning("Playwright render fallback for %s: %s", url, type(exc).__name__)
        return RenderResult(
            url=url,
            final_url=raw_res.final_url,
            status_code=raw_res.status_code,
            raw_html=raw_res.text,
            rendered_html=raw_res.text,
            mode_used="raw",
            is_spa=spa_detected,
            headers=raw_res.headers,
            render_diagnostics=diagnostics,
        )

    render_ms = int(round((time.monotonic() - started) * 1000))
    gap = compute_js_gap(raw_res.text, rendered_html)

    return RenderResult(
        url=url,
        final_url=final_rendered_url,
        status_code=raw_res.status_code,
        raw_html=raw_res.text,
        rendered_html=rendered_html,
        mode_used="rendered",
        is_spa=spa_detected,
        headers=raw_res.headers,
        js_gap=gap,
        accessibility_tree=a11y_tree,
        desktop_dom_telemetry=desktop_telemetry,
        mobile_dom_telemetry=mobile_telemetry,
        desktop_screenshot_path=desktop_shot,
        mobile_screenshot_path=mobile_shot,
        console_errors=console_errors,
        render_diagnostics=diagnostics,
        render_ms=render_ms,
    )
