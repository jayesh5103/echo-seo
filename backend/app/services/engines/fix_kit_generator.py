"""Ready-to-Paste Fix Kit Generator with `TO CONFIRM` honesty gating."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from typing import Any

from app.services.engines.geo_engine import AI_CRAWLERS
from app.services.engines.schema_engine import (
    generate_organization_jsonld,
    generate_website_jsonld,
)
from app.services.engines.types import EngineFinding


@dataclass
class GeneratedFixKitItem:
    """Unsaved FixKitItem artifact ready for DB persistence or ZIP export."""

    filename: str
    file_type: str  # "jsonld" | "txt" | "csv" | "md" | "html"
    target_location: str
    content: str
    ready_to_paste: bool = True
    unconfirmed_facts: list[str] = field(default_factory=list)


def _extract_site_name(pages_meta: list[dict[str, Any]]) -> str | None:
    for page in pages_meta:
        og = page.get("open_graph") or {}
        if isinstance(og, dict) and og.get("og:site_name"):
            return str(og["og:site_name"]).strip()
        title = page.get("title")
        if isinstance(title, str) and title.strip():
            # Take brand suffix/prefix if cleanly delimited
            for sep in (" | ", " - ", " — "):
                if sep in title:
                    parts = [p.strip() for p in title.split(sep) if p.strip()]
                    if parts:
                        return parts[-1]
            return title.strip()[:60]
    return None


def generate_fix_kit(
    *,
    target_url: str,
    findings: list[EngineFinding],
    pages_meta: list[dict[str, Any]],
    robots_raw_text: str = "",
) -> list[GeneratedFixKitItem]:
    """Build copy-paste ready remediation files directly from observed audit findings."""
    items: list[GeneratedFixKitItem] = []
    rule_ids = {f.rule_id for f in findings}

    # 1. Organization + WebSite JSON-LD if schema missing or incomplete
    if rule_ids.intersection(
        {"schema-none-detected", "schema-homepage-core-entities", "aeo-weak-entity-graph"}
    ):
        brand_name = _extract_site_name(pages_meta)
        org_json, org_unconfirmed = generate_organization_jsonld(
            name=brand_name, url=target_url
        )
        web_json, web_unconfirmed = generate_website_jsonld(name=brand_name, url=target_url)
        combined_unconfirmed = org_unconfirmed + [
            u for u in web_unconfirmed if u not in org_unconfirmed
        ]
        items.append(
            GeneratedFixKitItem(
                filename="01-organization-website.jsonld",
                file_type="jsonld",
                target_location="Homepage <head>",
                content=f"[\n{org_json},\n{web_json}\n]",
                ready_to_paste=len(combined_unconfirmed) == 0,
                unconfirmed_facts=combined_unconfirmed,
            )
        )

    # 2. robots.txt AI & Search Crawler policy patch
    if rule_ids.intersection(
        {
            "seo-robots-missing",
            "seo-robots-disallow-all",
            "geo-search-citability-bots-blocked",
            "geo-user-fetchers-blocked",
        }
    ):
        search_bots = [c.token for c in AI_CRAWLERS if c.group == "search_citability"]
        user_bots = [c.token for c in AI_CRAWLERS if c.group == "user_triggered"]
        lines = [
            "# EchoSEO Verified robots.txt Policy",
            "# Keeps search citability & user fetchers open while letting you govern training.",
            "User-agent: *",
            "Allow: /",
            "",
            "# Search Citability Crawlers",
        ]
        for bot in search_bots:
            lines.extend([f"User-agent: {bot}", "Allow: /"])
        lines.append("")
        lines.append("# User-Triggered Live Fetchers")
        for bot in user_bots:
            lines.extend([f"User-agent: {bot}", "Allow: /"])
        lines.extend(["", f"Sitemap: {target_url.rstrip('/')}/sitemap.xml"])
        items.append(
            GeneratedFixKitItem(
                filename="02-robots-policy.txt",
                file_type="txt",
                target_location="/robots.txt",
                content="\n".join(lines),
                ready_to_paste=True,
                unconfirmed_facts=[],
            )
        )

    # 3. Advisory /llms.txt draft (explicitly marked informational, 0 Google weight)
    if "geo-llms-txt-absent" in rule_ids:
        site_label = _extract_site_name(pages_meta) or target_url
        llms_lines = [
            f"# {site_label}",
            "",
            "> Advisory machine-readable directory (informational only; 0 Google ranking weight).",
            "",
            "## Key Pages",
        ]
        for p in pages_meta[:15]:
            p_url = str(p.get("url", ""))
            p_title = str(p.get("title") or p_url)
            if p_url:
                llms_lines.append(f"- [{p_title}]({p_url})")
        items.append(
            GeneratedFixKitItem(
                filename="03-llms-draft.txt",
                file_type="txt",
                target_location="/llms.txt (optional)",
                content="\n".join(llms_lines),
                ready_to_paste=True,
                unconfirmed_facts=[],
            )
        )

    # 4. Meta & Canonical CSV fixes for pages with title/description/canonical issues
    pages_needing_meta = [
        p
        for p in pages_meta
        if not p.get("title") or not p.get("meta_description") or not p.get("canonical_url")
    ]
    if pages_needing_meta:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "url",
                "current_title",
                "current_meta_description",
                "recommended_canonical",
                "action_needed",
            ]
        )
        unconfirmed_meta: list[str] = []
        for p in pages_needing_meta[:50]:
            p_url = str(p.get("url", ""))
            needs = []
            if not p.get("title"):
                needs.append("Add 50-60 char <title>")
                unconfirmed_meta.append(f"Title copy for {p_url}")
            if not p.get("meta_description"):
                needs.append("Add 120-155 char meta description")
                unconfirmed_meta.append(f"Meta description copy for {p_url}")
            if not p.get("canonical_url"):
                needs.append("Add self-referencing canonical")
            writer.writerow(
                [
                    p_url,
                    p.get("title") or "TO CONFIRM: Page Title",
                    p.get("meta_description") or "TO CONFIRM: Meta Description",
                    p.get("canonical_url") or p_url,
                    "; ".join(needs),
                ]
            )
        items.append(
            GeneratedFixKitItem(
                filename="04-meta-canonical-fixes.csv",
                file_type="csv",
                target_location="CMS / Page Templates",
                content=buf.getvalue(),
                ready_to_paste=len(unconfirmed_meta) == 0,
                unconfirmed_facts=unconfirmed_meta[:10],
            )
        )

    # 5. WCAG 2.2 CSS & Landmark Remediation Snippets
    wcag_findings = [f for f in findings if f.pillar == "WCAG" and f.severity != "Info"]
    if wcag_findings:
        snippets = [
            "<!-- EchoSEO WCAG 2.2 Remediation Pack -->",
            "<style>",
            "  /* SC 2.4.7 Focus Visible */",
            "  :focus-visible {",
            "    outline: 2px solid #C88BFF;",
            "    outline-offset: 2px;",
            "  }",
            "  /* SC 2.5.8 Target Size AA (>= 24x24px) */",
            "  a, button, [role='button'] {",
            "    min-width: 24px;",
            "    min-height: 24px;",
            "  }",
            "  /* SC 2.3.3 Reduced Motion */",
            "  @media (prefers-reduced-motion: reduce) {",
            "    *, *::before, *::after {",
            "      animation-duration: 0.01ms !important;",
            "      transition-duration: 0.01ms !important;",
            "    }",
            "  }",
            "</style>",
        ]
        if any(f.rule_id == "wcag-2.4.1-missing-skip-link" for f in wcag_findings):
            snippets.append(
                '<!-- Insert as first child of <body> -->\n'
                '<a class="sr-only focus:not-sr-only" href="#main">Skip to main content</a>'
            )
        items.append(
            GeneratedFixKitItem(
                filename="05-wcag-remediation.html",
                file_type="html",
                target_location="Global Layout <head> / <body>",
                content="\n".join(snippets),
                ready_to_paste=True,
                unconfirmed_facts=[],
            )
        )

    return items
