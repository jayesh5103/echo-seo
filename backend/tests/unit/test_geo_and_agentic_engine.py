"""Unit tests for geo_engine.py and agentic_engine.py (Module 2.3)."""

from __future__ import annotations

import httpx

from app.services.crawler.robots import parse_robots_txt
from app.services.engines.agentic_engine import (
    analyze_agentic_readiness,
    format_agentic_browsing_fraction,
    probe_agentic_endpoints,
)
from app.services.engines.geo_engine import (
    AI_CRAWLERS,
    analyze_page_geo,
    parse_content_signals,
    probe_geo_discovery_endpoints,
)


def test_17_ai_bot_matrix_distinguishes_search_training_and_user() -> None:
    assert len(AI_CRAWLERS) == 17
    robots_txt = """
User-agent: GPTBot
Disallow: /

User-agent: Google-Extended
Disallow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: PerplexityBot
Disallow: /
"""
    policy = parse_robots_txt(robots_txt)
    html = (
        "<html><head><meta name='author' content='Dr. Ada'>"
        "<meta property='article:modified_time' content='2026-10-12'></head>"
        "<body><p>"
        + " ".join(["EchoSEO measures 95% accuracy across 2026 audits with clear evidence."] * 15)
        + "</p><a href='https://w3.org'>W3C</a><a href='https://schema.org'>Schema</a>"
        "</body></html>"
    )
    res = analyze_page_geo(html, "https://example.com/", robots=policy)
    matrix = res.metrics["ai_crawler_matrix"]

    # Training opt-out is Info only, never conflated with search citability
    assert matrix["model_training"]["GPTBot"]["allowed"] is False
    assert matrix["model_training"]["Google-Extended"]["allowed"] is False
    assert matrix["search_citability"]["OAI-SearchBot"]["allowed"] is True
    assert matrix["search_citability"]["Googlebot"]["allowed"] is True
    assert matrix["search_citability"]["PerplexityBot"]["allowed"] is False

    rules = {f.rule_id: f for f in res.findings}
    assert rules["geo-model-training-bots-blocked"].severity == "Info"
    assert rules["geo-search-citability-bots-blocked"].severity == "High"
    assert "PerplexityBot" in rules["geo-search-citability-bots-blocked"].evidence
    assert "OAI-SearchBot" not in rules["geo-search-citability-bots-blocked"].evidence
    assert rules["geo-llms-txt-absent"].severity == "Info"


def test_content_signals_and_citability_gaps() -> None:
    signals = parse_content_signals(
        "Content-Signal: ai-train=no, search=yes\nUser-agent: *\nAllow: /",
        headers={"Content-Signal": "ai-input=yes"},
    )
    assert signals == {"ai-input": "yes", "ai-train": "no", "search": "yes"}

    thin_js_html = "<html><body><p>Hello world</p></body></html>"
    res = analyze_page_geo(thin_js_html, "https://example.com/", has_js_gap=True)
    rule_ids = {f.rule_id for f in res.findings}
    assert "geo-weak-top30-answer-density" in rule_ids
    assert "geo-low-citation-density" in rule_ids
    assert "geo-missing-author-provenance" in rule_ids
    assert "geo-missing-date-provenance" in rule_ids
    assert "geo-ssr-citability-risk" in rule_ids


async def test_geo_and_agentic_endpoint_probes_and_webmcp() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/llms.txt":
            return httpx.Response(200, text="# EchoSEO\n## Docs\n- [Guide](/docs)\n")
        if request.url.path == "/.well-known/ard.json":
            return httpx.Response(200, json={"version": "1.0", "endpoints": []})
        if request.url.path == "/ai-catalog.json":
            return httpx.Response(404)
        return httpx.Response(
            200,
            headers={"Content-Type": "text/markdown; charset=utf-8", "Vary": "Accept"},
            text="# Markdown homepage",
        )

    transport = httpx.MockTransport(handler)
    geo_probe = await probe_geo_discovery_endpoints(
        "https://93.184.216.34/", allow_local=True, transport=transport
    )
    assert geo_probe["llms_txt"]["present"] is True
    assert geo_probe["llms_txt"]["link_count"] == 1
    assert geo_probe["markdown_negotiation"]["supported"] is True

    agentic_probe = await probe_agentic_endpoints(
        "https://93.184.216.34/", allow_local=True, transport=transport
    )
    assert agentic_probe["ard_json"]["present"] is True
    assert agentic_probe["ai_catalog_json"]["present"] is False

    html = """<!DOCTYPE html>
    <html><head><link rel="license" href="/rsl.xml" /></head>
    <body>
      <form><input type="text" /></form>
      <script>navigator.modelContext.registerTool({name: 'search'});</script>
    </body></html>"""
    ag = analyze_agentic_readiness(
        html,
        "https://93.184.216.34/",
        endpoint_probe=agentic_probe,
        lighthouse_agentic_passed=5,
        lighthouse_agentic_total=7,
    )
    assert ag.metrics["webmcp_detected"] is True
    assert ag.metrics["rsl_present"] is True
    assert ag.metrics["ard_json_present"] is True
    assert ag.metrics["lighthouse_agentic_browsing"] == "5/7"
    assert format_agentic_browsing_fraction(5, 7) == "5/7"
    assert any(f.rule_id == "agentic-unnamed-forms" for f in ag.findings)
