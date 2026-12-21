"""Plain-English issue library for EchoSEO audit findings.

Maps every finding `rule_id` pattern to human-readable descriptions
written for small business owners, marketing managers, agency clients,
and individuals — not just SEO specialists.

Each entry provides:
- title: plain-English headline
- what_it_means: what the issue is in everyday language
- why_it_matters: business impact (traffic, conversions, legal risk)
- how_to_fix: step-by-step remediation in non-technical terms
- business_impact: one-line business consequence
- fix_effort: estimated effort level (Low / Medium / High)
- estimated_traffic_impact: expected traffic impact (Low / Medium / High)
"""

from __future__ import annotations

from typing import Any

# Default fallback when no rule_id match is found
DEFAULT_PLAIN_ENGLISH: dict[str, str] = {
    "title": "Issue detected",
    "what_it_means": "EchoSEO found something on your page that could be improved.",
    "why_it_matters": "Fixing this can help more people find and use your site.",
    "how_to_fix": "Review the recommendation below and apply the fix kit provided.",
    "business_impact": "May reduce visibility or usability.",
    "fix_effort": "Medium",
    "estimated_traffic_impact": "Low",
}


def _match_rule(rule_id: str) -> dict[str, str]:
    """Return the plain-English description for a given rule_id.

    Uses prefix matching so a single entry can cover many related rules.
    """
    rid = rule_id.lower()
    for prefix, desc in _PLAIN_ENGLISH_LIBRARY.items():
        if rid.startswith(prefix):
            return desc
    return DEFAULT_PLAIN_ENGLISH


def enrich_finding(finding: dict[str, Any]) -> dict[str, Any]:
    """Attach a `plain_english` block to a finding dict.

    Returns a new dict with the original fields plus `plain_english`.
    """
    rule_id = finding.get("rule_id", "")
    plain = _match_rule(rule_id)
    return {**finding, "plain_english": plain}


def enrich_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach `plain_english` blocks to a list of finding dicts."""
    return [enrich_finding(f) for f in findings]


# ---------------------------------------------------------------------------
# Plain-English library — keyed by rule_id prefix
# ---------------------------------------------------------------------------

_PLAIN_ENGLISH_LIBRARY: dict[str, dict[str, str]] = {
    # ---- SEO: Title tags ----
    "seo_title_missing": {
        "title": "Missing page title",
        "what_it_means": "One or more pages on your site don't have a page title. This is the headline that shows in browser tabs and Google search results.",
        "why_it_matters": "Without a title, Google doesn't know what your page is about, so it may not show up in relevant searches. Visitors also won't know what to expect.",
        "how_to_fix": "Add a clear, descriptive title to each page (50–60 characters) that includes your main topic or business name.",
        "business_impact": "Lower search rankings and fewer clicks from search results.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Medium",
    },
    "seo_title_too_long": {
        "title": "Page title too long",
        "what_it_means": "A page title exceeds 60 characters, so Google may cut it off in search results.",
        "why_it_matters": "Truncated titles look incomplete and can reduce click-through rates.",
        "how_to_fix": "Shorten the title to under 60 characters while keeping the most important keywords first.",
        "business_impact": "Fewer people clicking through to your site.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    "seo_title_too_short": {
        "title": "Page title too short",
        "what_it_means": "A page title is under 30 characters and may not describe the page well enough.",
        "why_it_matters": "Very short titles don't give Google or visitors enough context about the page.",
        "how_to_fix": "Expand the title to 30–60 characters with a clear description of what the page offers.",
        "business_impact": "Missed opportunities to appear in relevant searches.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    # ---- SEO: Meta descriptions ----
    "seo_meta_missing": {
        "title": "Missing meta description",
        "what_it_means": "A page doesn't have a meta description — the short summary that appears under the title in search results.",
        "why_it_matters": "Without a description, Google may pull random text from your page, which might not be compelling.",
        "how_to_fix": "Write a 120–160 character summary that explains what the page is about and includes a call to action.",
        "business_impact": "Lower click-through rates from search results.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Medium",
    },
    # ---- SEO: Headings ----
    "seo_h1_missing": {
        "title": "Missing main heading (H1)",
        "what_it_means": "A page doesn't have an H1 heading — the main title visitors see at the top of the content.",
        "why_it_matters": "H1 headings tell both visitors and search engines what the page is primarily about.",
        "how_to_fix": "Add one clear H1 heading per page that summarizes the main topic.",
        "business_impact": "Confused visitors and weaker SEO signals.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    "seo_h1_multiple": {
        "title": "Multiple main headings (H1)",
        "what_it_means": "A page has more than one H1 heading.",
        "why_it_matters": "Multiple H1s can confuse search engines about which topic is most important on the page.",
        "how_to_fix": "Keep only one H1 per page. Use H2 or H3 for subheadings instead.",
        "business_impact": "Diluted SEO focus on the page's main topic.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    # ---- SEO: Images ----
    "seo_image_missing_alt": {
        "title": "Image missing alt text",
        "what_it_means": "An image on your site doesn't have alternative (alt) text describing what it shows.",
        "why_it_matters": "Alt text helps visually impaired users understand images and helps your images appear in image search.",
        "how_to_fix": "Add short, descriptive alt text to every meaningful image.",
        "business_impact": "Lost accessibility and image search traffic.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    "seo_image_large": {
        "title": "Oversized image slowing the page",
        "what_it_means": "An image file is larger than necessary, making the page load slower.",
        "why_it_matters": "Slow-loading images frustrate visitors and hurt your search rankings.",
        "how_to_fix": "Compress the image or serve it in a modern format like WebP. Aim for images under 100KB where possible.",
        "business_impact": "Slower page load means higher bounce rate and lower rankings.",
        "fix_effort": "Medium",
        "estimated_traffic_impact": "Medium",
    },
    # ---- SEO: Canonical / Hreflang ----
    "seo_canonical_missing": {
        "title": "Missing canonical URL",
        "what_it_means": "A page doesn't declare which version is the 'master' copy when similar content exists elsewhere.",
        "why_it_matters": "Without a canonical tag, search engines may split ranking signals between duplicate pages.",
        "how_to_fix": "Add a canonical tag pointing to the preferred version of the page.",
        "business_impact": "Duplicate content can dilute ranking power.",
        "fix_effort": "Medium",
        "estimated_traffic_impact": "Low",
    },
    "seo_hreflang_missing": {
        "title": "Missing language targeting",
        "what_it_means": "Your site has multiple language versions but doesn't tell search engines which version to show to which region.",
        "why_it_matters": "Visitors may see the wrong language version, leading to confusion and bounces.",
        "how_to_fix": "Add hreflang tags to indicate which language and country each page version targets.",
        "business_impact": "Wrong audience sees your content, reducing conversions.",
        "fix_effort": "High",
        "estimated_traffic_impact": "Medium",
    },
    # ---- SEO: Technical ----
    "seo_robots_missing": {
        "title": "Missing robots.txt",
        "what_it_means": "Your site doesn't have a robots.txt file, which tells search engine bots which pages they can or cannot crawl.",
        "why_it_matters": "Without it, bots may crawl private or unimportant pages, wasting your crawl budget.",
        "how_to_fix": "Create a robots.txt file at your domain root (e.g., example.com/robots.txt).",
        "business_impact": "Inefficient crawling may delay new content appearing in search.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    "seo_sitemap_missing": {
        "title": "Missing XML sitemap",
        "what_it_means": "Your site doesn't publish an XML sitemap listing all important pages.",
        "why_it_matters": "Sitemaps help search engines discover all your pages, especially new or deep ones.",
        "how_to_fix": "Generate and submit an XML sitemap via Google Search Console.",
        "business_impact": "Some pages may not be discovered or indexed.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    "seo_https_missing": {
        "title": "Site not using HTTPS",
        "what_it_means": "Your site loads over HTTP instead of HTTPS (no padlock icon in the browser).",
        "why_it_matters": "Browsers mark HTTP sites as 'Not Secure,' which scares visitors and hurts rankings.",
        "how_to_fix": "Install an SSL certificate and redirect all traffic to HTTPS.",
        "business_impact": "Visitors may leave due to security warnings; rankings suffer.",
        "fix_effort": "Medium",
        "estimated_traffic_impact": "High",
    },
    "seo_mobile_unfriendly": {
        "title": "Page not mobile-friendly",
        "what_it_means": "The page is difficult to read or navigate on a phone.",
        "why_it_matters": "Most web traffic is on mobile. Google ranks mobile-friendly sites higher.",
        "how_to_fix": "Use a responsive design that adjusts to screen size. Tap targets should be easy to hit with a finger.",
        "business_impact": "Higher bounce rate on mobile and lower mobile rankings.",
        "fix_effort": "High",
        "estimated_traffic_impact": "High",
    },
    # ---- SEO: Core Web Vitals ----
    "seo_lcp_slow": {
        "title": "Slow page load (LCP)",
        "what_it_means": "The main content of the page takes too long to appear.",
        "why_it_matters": "Slow pages frustrate visitors and Google uses load speed as a ranking factor.",
        "how_to_fix": "Optimize images, enable caching, and consider faster hosting or a CDN.",
        "business_impact": "Higher bounce rates and lower search rankings.",
        "fix_effort": "Medium",
        "estimated_traffic_impact": "High",
    },
    "seo_cls_unstable": {
        "title": "Page layout shifts while loading",
        "what_it_means": "Page elements jump around as the page loads.",
        "why_it_matters": "Shifting content can cause accidental clicks and feels broken to visitors.",
        "how_to_fix": "Set width/height on images and videos so they don't push content around when they load.",
        "business_impact": "Poor user experience and lower rankings.",
        "fix_effort": "Medium",
        "estimated_traffic_impact": "Medium",
    },
    "seo_inp_slow": {
        "title": "Page slow to respond to clicks",
        "what_it_means": "The page takes too long to respond when a visitor clicks or taps.",
        "why_it_matters": "Unresponsive pages feel broken and drive visitors away.",
        "how_to_fix": "Reduce heavy JavaScript and defer non-critical scripts.",
        "business_impact": "Lower engagement and conversion rates.",
        "fix_effort": "High",
        "estimated_traffic_impact": "Medium",
    },
    # ---- AEO: Direct answers ----
    "aeo_answer_missing": {
        "title": "No direct answer block",
        "what_it_means": "The page doesn't include a 40–60 word direct answer that search engines can feature in AI Overviews and voice search.",
        "why_it_matters": "Without a clear answer block, your content is less likely to appear in AI-generated search results.",
        "how_to_fix": "Add a concise 40–60 word summary near the top of the page that directly answers the main question.",
        "business_impact": "Missed AI Overview and voice search visibility.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Medium",
    },
    "aeo_question_heading_missing": {
        "title": "Missing question-style heading",
        "what_it_means": "The page doesn't use headings phrased as questions (e.g., 'How much does shipping cost?').",
        "why_it_matters": "Question headings match how people actually search and speak to voice assistants.",
        "how_to_fix": "Rephrase at least one heading per page as a direct question your audience asks.",
        "business_impact": "Less likely to appear in 'People Also Ask' and voice results.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    # ---- GEO / Agentic ----
    "geo_citability_low": {
        "title": "Low AI citability score",
        "what_it_means": "Your content is not structured in a way that AI models (ChatGPT, Claude, Perplexity) can easily cite.",
        "why_it_matters": "AI answers are becoming a major source of traffic. If AI can't cite you, you're invisible there.",
        "how_to_fix": "Add clear entity mentions, citations, structured data, and an llms.txt file.",
        "business_impact": "Missed referral traffic from AI search platforms.",
        "fix_effort": "Medium",
        "estimated_traffic_impact": "Medium",
    },
    "geo_llmstxt_missing": {
        "title": "Missing llms.txt file",
        "what_it_means": "Your site doesn't have an llms.txt file — a simple guide that helps AI models understand your site.",
        "why_it_matters": "Without llms.txt, AI models must guess what your site is about.",
        "how_to_fix": "Publish an llms.txt at your domain root summarizing your site and key pages.",
        "business_impact": "Reduced visibility in AI search answers.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    "geo_webmcp_missing": {
        "title": "No WebMCP registration",
        "what_it_means": "Your site doesn't expose interactive workflows via WebMCP for AI agents.",
        "why_it_matters": "AI agents increasingly complete tasks directly on websites. Without WebMCP, they can't interact with yours.",
        "how_to_fix": "Register key workflows (booking, contact, quote) via a /.well-known/ard.json file.",
        "business_impact": "AI agents can't transact on your site, losing potential customers.",
        "fix_effort": "High",
        "estimated_traffic_impact": "Low",
    },
    # ---- WCAG: Contrast ----
    "wcag_contrast_fail": {
        "title": "Hard-to-read text contrast",
        "what_it_means": "Some text on your page doesn't have enough contrast against its background color.",
        "why_it_matters": "Low-contrast text is difficult to read for people with visual impairments and in bright sunlight.",
        "how_to_fix": "Darken light text or lighten dark backgrounds. Aim for dark text on light backgrounds (or vice versa).",
        "business_impact": "Visitors may leave; potential accessibility legal risk.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    # ---- WCAG: Alt text ----
    "wcag_alt_decorative": {
        "title": "Decorative image not marked as decorative",
        "what_it_means": "A purely decorative image has alt text when it should be marked as decorative (empty alt).",
        "why_it_matters": "Screen reader users hear unnecessary descriptions for decorative images.",
        "how_to_fix": "Set empty alt text (alt=\"\") on purely decorative images.",
        "business_impact": "Slightly worse experience for screen reader users.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    # ---- WCAG: Headings ----
    "wcag_heading_order": {
        "title": "Skipped heading levels",
        "what_it_means": "Headings jump levels (e.g., from H1 to H3) without an H2 in between.",
        "why_it_matters": "Skipped levels confuse screen reader users navigating by headings.",
        "how_to_fix": "Use headings in order: H1, then H2, then H3 — don't skip levels.",
        "business_impact": "Poor accessibility for assistive technology users.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    # ---- WCAG: Touch targets ----
    "wcag_touch_target_small": {
        "title": "Tap targets too small",
        "what_it_means": "Buttons or links are smaller than 24×24 CSS pixels, making them hard to tap on mobile.",
        "why_it_matters": "Small tap targets frustrate mobile users and fail accessibility guidelines.",
        "how_to_fix": "Make interactive elements at least 24×24 pixels (44×44 is more comfortable).",
        "business_impact": "Mobile visitors may mis-tap and leave.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
    # ---- WCAG: Focus ----
    "wcag_focus_indicator_missing": {
        "title": "Missing keyboard focus indicator",
        "what_it_means": "Interactive elements don't show a visible outline when navigated with a keyboard.",
        "why_it_matters": "Keyboard-only users can't tell where they are on the page.",
        "how_to_fix": "Ensure all buttons and links show a clear focus outline when tabbed to.",
        "business_impact": "Excludes keyboard and assistive technology users.",
        "fix_effort": "Medium",
        "estimated_traffic_impact": "Low",
    },
    # ---- WCAG: Forms ----
    "wcag_form_label_missing": {
        "title": "Form field missing label",
        "what_it_means": "A form field doesn't have an associated label describing what to enter.",
        "why_it_matters": "Without labels, screen reader users don't know what information to provide.",
        "how_to_fix": "Add a label element or aria-label to every form field.",
        "business_impact": "Visitors can't complete forms, losing leads and sales.",
        "fix_effort": "Low",
        "estimated_traffic_impact": "Low",
    },
}


def get_plain_english_for_rule(rule_id: str) -> dict[str, str]:
    """Public helper to look up plain-English text by rule_id."""
    return _match_rule(rule_id)
