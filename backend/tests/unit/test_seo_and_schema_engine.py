"""Unit tests for schema_engine.py and seo_engine.py (Module 2.1)."""

from __future__ import annotations

import json

from app.services.crawler.bfs_crawler import CrawledPageRecord, CrawlSummary
from app.services.crawler.renderer import compute_js_gap
from app.services.crawler.robots import RobotsPolicy
from app.services.crawler.sitemap import SitemapReport
from app.services.engines.schema_engine import (
    analyze_structured_data,
    generate_organization_jsonld,
    generate_website_jsonld,
)
from app.services.engines.seo_engine import (
    analyze_page_seo,
    analyze_site_seo,
)


def _well_formed_homepage_html() -> str:
    prose = " ".join(["EchoSEO helps engineering teams audit search quality."] * 35)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>EchoSEO Unified Search & Accessibility Intelligence</title>
  <meta
    name="description"
    content="Audit SEO, AEO, GEO, and WCAG 2.2 accessibility with evidence and fix kits."
  />
  <link rel="canonical" href="https://example.com/" />
  <meta property="og:title" content="EchoSEO" />
  <meta property="og:description" content="Unified search and accessibility platform." />
  <meta property="og:image" content="https://example.com/og.png" />
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@graph": [
      {{
        "@type": "Organization",
        "@id": "https://example.com/#organization",
        "name": "EchoSEO",
        "url": "https://example.com/",
        "sameAs": ["https://github.com/jayesh5103/echo-seo"]
      }},
      {{
        "@type": "WebSite",
        "@id": "https://example.com/#website",
        "name": "EchoSEO",
        "url": "https://example.com/"
      }}
    ]
  }}
  </script>
</head>
<body>
  <main>
    <h1>Unified SEO, AEO, GEO &amp; WCAG Platform</h1>
    <p>{prose}</p>
    <img src="/hero.webp" alt="EchoSEO dashboard preview" width="800" height="450" />
    <img src="/decor.svg" alt="" width="24" height="24" />
    <img src="/pixel.gif" width="1" height="1" />
    <a href="/docs">Read the technical documentation</a>
  </main>
</body>
</html>"""


def test_schema_valid_homepage_and_deprecations() -> None:
    res = analyze_structured_data(
        _well_formed_homepage_html(), page_url="https://example.com/", is_homepage=True
    )
    assert res.score == 100.0
    assert res.has_organization is True
    assert res.has_website is True
    assert res.has_at_id is True
    assert res.has_same_as is True
    assert res.findings == []

    # Test 2024-2026 deprecations + FAQPage Info-only rule + self-serving review
    mixed_html = """<!DOCTYPE html><html><head>
    <script type="application/ld+json">{bad json</script>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@graph": [
        {"@type": "HowTo", "name": "Legacy guide"},
        {"@type": "FAQPage", "mainEntity": []},
        {
          "@type": "LocalBusiness",
          "name": "Acme",
          "address": "123 Main",
          "aggregateRating": {"ratingValue": "5"}
        }
      ]
    }
    </script>
    </head><body></body></html>"""
    mixed = analyze_structured_data(mixed_html, page_url="https://example.com/guide")
    rules = {f.rule_id: f for f in mixed.findings}
    assert "schema-invalid-json" in rules
    assert rules["schema-deprecated-howto"].severity == "Medium"
    assert rules["schema-retired-rich-result-faqpage"].severity == "Info"
    assert "schema-self-serving-review" in rules


def test_schema_generators_include_to_confirm_for_missing_facts() -> None:
    org_json, unconfirmed = generate_organization_jsonld(name=None, url="https://example.com/")
    parsed = json.loads(org_json)
    assert parsed["@type"] == "Organization"
    assert parsed["name"].startswith("TO CONFIRM:")
    assert len(unconfirmed) == 3

    web_json, web_unconfirmed = generate_website_jsonld(name="EchoSEO", url="https://example.com/")
    assert json.loads(web_json)["publisher"]["@id"] == "https://example.com/#organization"
    assert web_unconfirmed == []


def test_page_seo_happy_path_and_edge_cases() -> None:
    clean = analyze_page_seo(
        _well_formed_homepage_html(),
        "https://example.com/",
        is_homepage=True,
    )
    assert clean.score >= 95.0
    assert clean.metrics["images"]["tracking_pixels"] == 1
    assert clean.metrics["images"]["decorative"] == 1
    assert clean.metrics["images"]["content"] == 1

    # Broken / problematic page
    bad_html = """<!DOCTYPE html>
    <html><head>
      <meta name="robots" content="noindex" />
      <link rel="canonical" href="/relative-path" />
      <link rel="canonical" href="https://other.com/dup" />
      <link rel="alternate" hreflang="en-UK" href="https://example.com/uk" />
    </head><body>
      <h1>First</h1><h1>Second</h1>
      <img src="/photo.jpg" />
      <a href="https://external.org" target="_blank">click here</a>
    </body></html>"""
    bad = analyze_page_seo(bad_html, "https://example.com/Bad_Path", is_homepage=True)
    rule_ids = {f.rule_id for f in bad.findings}
    assert "seo-missing-title" in rule_ids
    assert "seo-missing-meta-description" in rule_ids
    assert "seo-multiple-canonicals" in rule_ids
    assert "seo-noindex-detected" in rule_ids
    assert "seo-multiple-h1" in rule_ids
    assert "seo-missing-mobile-viewport" in rule_ids
    assert "seo-images-missing-alt" in rule_ids
    assert "seo-images-missing-dimensions" in rule_ids
    assert "seo-generic-anchor-text" in rule_ids
    assert "seo-unsafe-target-blank" in rule_ids
    assert "seo-invalid-hreflang-code" in rule_ids
    assert "seo-url-hygiene" in rule_ids
    assert bad.subscores["technical"] is not None and bad.subscores["technical"] < 50.0
    assert bad.score < 70.0


def test_page_seo_js_gap_and_hreflang_reciprocity() -> None:
    raw = "<html><head><title>App</title></head><body><div id='root'></div></body></html>"
    rendered = _well_formed_homepage_html()
    gap = compute_js_gap(raw, rendered)
    res = analyze_page_seo(rendered, "https://example.com/", is_homepage=True, js_gap=gap)
    assert any(f.rule_id == "seo-js-rendering-gap" for f in res.findings)
    assert res.metrics["has_js_gap"] is True

    # Reciprocity test across two pages
    en_html = """<!DOCTYPE html><html><head>
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>English Page Title For EchoSEO Testing</title>
      <meta
        name="description"
        content="A long enough English meta description for EchoSEO unit testing coverage."
      />
      <link rel="canonical" href="https://example.com/en" />
      <link rel="alternate" hreflang="en" href="https://example.com/en" />
      <link rel="alternate" hreflang="fr" href="https://example.com/fr" />
      <link rel="alternate" hreflang="x-default" href="https://example.com/en" />
    </head><body><h1>English</h1></body></html>"""
    fr_html = """<!DOCTYPE html><html><head>
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>French Page Title For EchoSEO Testing</title>
      <meta
        name="description"
        content="A long enough French meta description for EchoSEO unit testing coverage."
      />
      <link rel="canonical" href="https://example.com/fr" />
      <link rel="alternate" hreflang="fr" href="https://example.com/fr" />
      <link rel="alternate" hreflang="x-default" href="https://example.com/en" />
    </head><body><h1>Francais</h1></body></html>"""

    r_en = analyze_page_seo(en_html, "https://example.com/en")
    r_fr = analyze_page_seo(fr_html, "https://example.com/fr")
    crawl = CrawlSummary(
        start_url="https://example.com/en",
        canonical_host="example.com",
        robots_policy=RobotsPolicy(status="ok", http_status=200, disallow_all_wildcard=True),
        sitemaps=[],
        pages=[
            CrawledPageRecord(
                url="https://example.com/en", url_hash="1", depth=0, status_code=200, html=en_html
            ),
            CrawledPageRecord(
                url="https://example.com/fr", url_hash="2", depth=1, status_code=404, html=fr_html
            ),
        ],
        pages_crawled=2,
    )
    site_res = analyze_site_seo(
        crawl,
        {"https://example.com/en": r_en, "https://example.com/fr": r_fr},
        cwv={"lcp_ms": 3200.0, "inp_ms": 250.0, "cls": 0.18},
    )
    site_rules = {f.rule_id for f in site_res.findings}
    assert "seo-robots-disallow-all" in site_rules
    assert "seo-sitemap-missing" in site_rules
    assert "seo-broken-internal-page" in site_rules
    assert "seo-hreflang-missing-return-tag" in site_rules
    assert "cwv-lcp-threshold" in site_rules
    assert "cwv-inp-threshold" in site_rules
    assert "cwv-cls-threshold" in site_rules
    # Verify FID is never referenced
    for f in site_res.findings:
        assert "FID" not in f.title and "FID" not in f.evidence

    # Verify with valid sitemap & ok robots
    crawl_ok = CrawlSummary(
        start_url="https://example.com/en",
        canonical_host="example.com",
        robots_policy=RobotsPolicy(status="ok", http_status=200, disallow_all_wildcard=False),
        sitemaps=[SitemapReport(url="https://example.com/sitemap.xml", kind="urlset", url_count=2)],
        pages=[
            CrawledPageRecord(
                url="https://example.com/en", url_hash="1", depth=0, status_code=200, html=en_html
            )
        ],
        pages_crawled=1,
    )
    ok_site = analyze_site_seo(crawl_ok, {"https://example.com/en": r_en})
    assert ok_site.subscores["cwv"] is None
    assert ok_site.score >= 85.0
