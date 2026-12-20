"""Classic SEO engine: Technical, On-Page, Images, Hreflang, JS-Gap & Site checks."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from app.services.crawler.bfs_crawler import CrawlSummary, is_same_site_host, normalize_crawl_url
from app.services.crawler.renderer import JsGapResult
from app.services.engines.schema_engine import SchemaAnalysis, analyze_structured_data
from app.services.engines.types import (
    EngineFinding,
    EngineResult,
    Severity,
    compute_deduction_score,
)

TITLE_MIN = 30
TITLE_MAX = 60
META_DESC_MIN = 70
META_DESC_MAX = 160
THIN_WORD_THRESHOLD = 250

_WS_RE = re.compile(r"\s+")
_HREFLANG_RE = re.compile(r"^(x-default|[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-[A-Z]{2})?)$")
_INVALID_REGION_HINTS = {"uk": "GB"}
_GENERIC_ANCHORS = frozenset({"click here", "read more", "learn more", "here", "more", "link"})
_NEXT_GEN_EXTS = (".webp", ".avif", ".svg")


@dataclass
class ImageClassification:
    """Classified image inventory reused by both SEO and WCAG 2.2 engines."""

    total: int = 0
    content_images: int = 0
    control_images: int = 0
    decorative_images: int = 0
    tracking_pixels: int = 0
    missing_alt_content: list[str] = field(default_factory=list)
    missing_alt_controls: list[str] = field(default_factory=list)
    missing_dimensions: list[str] = field(default_factory=list)
    non_next_gen: list[str] = field(default_factory=list)


@dataclass
class HreflangEntry:
    """Parsed `<link rel='alternate' hreflang='...'>` record."""

    hreflang: str
    href: str
    valid_syntax: bool


def _clean_text(raw: str | None) -> str:
    if not raw:
        return ""
    return _WS_RE.sub(" ", raw).strip()


def _parse_int_dim(raw: Any) -> int | None:
    if raw is None:
        return None
    s = str(raw).strip().lower().removesuffix("px")
    return int(s) if s.isdigit() else None


def classify_page_images(soup: BeautifulSoup) -> ImageClassification:
    """Classify every `<img>` into tracking pixel, decorative, control, or content."""
    stats = ImageClassification()
    for img in soup.find_all("img"):
        if not isinstance(img, Tag):
            continue
        stats.total += 1
        src = _clean_text(str(img.get("src", "") or img.get("data-src", "")))[:120] or "<no-src>"
        w = _parse_int_dim(img.get("width"))
        h = _parse_int_dim(img.get("height"))

        # 1. Tracking pixels (<= 2x2 px)
        if w is not None and h is not None and w <= 2 and h <= 2:
            stats.tracking_pixels += 1
            continue

        alt_attr = img.get("alt")
        role = str(img.get("role", "")).strip().lower()
        aria_hidden = str(img.get("aria-hidden", "")).strip().lower() == "true"
        parent_control = img.find_parent(["a", "button"])

        # 2. Interactive control image (inside <a> or <button>)
        if parent_control is not None:
            stats.control_images += 1
            parent_text = _clean_text(parent_control.get_text(" ", strip=True))
            parent_aria = _clean_text(
                str(parent_control.get("aria-label", "") or parent_control.get("title", ""))
            )
            img_aria = _clean_text(str(img.get("aria-label", "")))
            alt_str = _clean_text(str(alt_attr)) if alt_attr is not None else ""
            if not (alt_str or img_aria or parent_text or parent_aria):
                stats.missing_alt_controls.append(src)
        # 3. Decorative image
        elif (
            (alt_attr is not None and str(alt_attr).strip() == "")
            or role
            in (
                "presentation",
                "none",
            )
            or aria_hidden
        ):
            stats.decorative_images += 1
        # 4. Content image
        else:
            stats.content_images += 1
            if alt_attr is None or not _clean_text(str(alt_attr)):
                stats.missing_alt_content.append(src)

        if w is None or h is None:
            stats.missing_dimensions.append(src)

        # Check next-gen format (skip data URIs and SVGs)
        lower_src = src.lower().split("?", 1)[0]
        in_picture = img.find_parent("picture") is not None
        if (
            lower_src
            and not lower_src.startswith("data:")
            and not lower_src.endswith(_NEXT_GEN_EXTS)
            and not in_picture
        ):
            stats.non_next_gen.append(src)

    return stats


def _validate_hreflang_code(code: str) -> tuple[bool, str | None]:
    trimmed = code.strip()
    if trimmed == "x-default":
        return True, None
    parts = trimmed.split("-")
    if len(parts) == 2 and parts[1].lower() in _INVALID_REGION_HINTS:
        suggested = f"{parts[0].lower()}-{_INVALID_REGION_HINTS[parts[1].lower()]}"
        return False, f"Invalid region '{parts[1]}' in '{trimmed}' (use '{suggested}')"
    if _HREFLANG_RE.match(trimmed):
        return True, None
    return False, f"Malformed hreflang code '{trimmed}' (expected ISO 639-1 / ISO 3166-1)"


def _extract_visible_word_count(soup: BeautifulSoup) -> int:
    clone = BeautifulSoup(str(soup), "lxml")
    body = clone.body or clone
    for hidden in body.find_all(["script", "style", "noscript", "template"]):
        hidden.decompose()
    text = _clean_text(body.get_text(" ", strip=True))
    return len(text.split()) if text else 0


def _evaluate_cwv(cwv: dict[str, float | None] | None) -> tuple[float | None, list[EngineFinding]]:
    """Evaluate Core Web Vitals using strictly LCP, INP, and CLS (never FID)."""
    if not cwv:
        return None, []
    findings: list[EngineFinding] = []
    lcp = cwv.get("lcp_ms")
    inp = cwv.get("inp_ms")
    cls_val = cwv.get("cls")

    if lcp is None and inp is None and cls_val is None:
        return None, []

    if lcp is not None and lcp > 2500:
        lcp_sev: Severity = "High" if lcp > 4000 else "Medium"
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Performance",
                rule_id="cwv-lcp-threshold",
                severity=lcp_sev,
                title="Largest Contentful Paint (LCP) exceeds 2.5s",
                evidence=f"Observed LCP = {round(lcp / 1000, 2)}s (target <= 2.5s)",
                recommendation=(
                    "Preload the LCP hero image/font, inline critical CSS, and eliminate "
                    "render-blocking scripts."
                ),
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Re-test PSI/CrUX and verify LCP <= 2500ms at p75.",
            )
        )
    if inp is not None and inp > 200:
        inp_sev: Severity = "High" if inp > 500 else "Medium"
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Performance",
                rule_id="cwv-inp-threshold",
                severity=inp_sev,
                title="Interaction to Next Paint (INP) exceeds 200ms",
                evidence=f"Observed INP = {round(inp)}ms (target <= 200ms)",
                recommendation=(
                    "Break up long main-thread tasks (>50ms), defer non-essential third-party JS, "
                    "and minimize DOM size."
                ),
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Verify INP <= 200ms at p75 in CrUX / PSI.",
            )
        )
    if cls_val is not None and cls_val > 0.1:
        cls_sev: Severity = "High" if cls_val > 0.25 else "Medium"
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Performance",
                rule_id="cwv-cls-threshold",
                severity=cls_sev,
                title="Cumulative Layout Shift (CLS) exceeds 0.1",
                evidence=f"Observed CLS = {round(cls_val, 3)} (target <= 0.1)",
                recommendation=(
                    "Reserve explicit width/height on images/embeds and avoid late-injected "
                    "banners above the fold."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm CLS <= 0.1 in Lighthouse and CrUX.",
            )
        )

    score = compute_deduction_score(findings)
    return score, findings


def analyze_page_seo(
    html: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    status_code: int | None = 200,
    is_homepage: bool = False,
    js_gap: JsGapResult | None = None,
) -> EngineResult:
    """Analyze a single page for classic SEO (On-Page, Images, Hreflang, Schema, JS-Gap)."""
    soup = BeautifulSoup(html, "lxml")
    lower_headers = {k.lower(): v for k, v in (headers or {}).items()}
    parsed_url = urlparse(url)
    site_host = (parsed_url.hostname or "").lower()
    findings: list[EngineFinding] = []

    # 1. Title & Meta Description
    title_el = soup.find("title")
    title = _clean_text(title_el.get_text(" ", strip=True)) if title_el else ""
    if not title:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-missing-title",
                severity="Critical",
                title="Missing or empty <title> tag",
                evidence=f"No non-empty <title> found on {url}",
                recommendation="Add a unique, descriptive <title> tag (50–60 characters).",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect <head> for a single <title> between 30 and 60 chars.",
                page_url=url,
            )
        )
    elif len(title) < TITLE_MIN:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-title-too-short",
                severity="Low",
                title=f"Title tag is short ({len(title)} chars)",
                evidence=f"Title: {title!r}",
                recommendation=f"Expand <title> to {TITLE_MIN}–{TITLE_MAX} characters with intent.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm title length is >= 30 characters.",
                page_url=url,
            )
        )
    elif len(title) > TITLE_MAX:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-title-too-long",
                severity="Low",
                title=f"Title tag exceeds {TITLE_MAX} chars ({len(title)} chars)",
                evidence=f"Title: {title[:90]!r}",
                recommendation=f"Tighten <title> under {TITLE_MAX} chars to avoid SERP truncation.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm title length is <= 60 characters.",
                page_url=url,
            )
        )

    meta_desc_el = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    meta_desc = (
        _clean_text(str(meta_desc_el.get("content", ""))) if isinstance(meta_desc_el, Tag) else ""
    )
    if not meta_desc:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-missing-meta-description",
                severity="Medium",
                title="Missing meta description",
                evidence=f"No <meta name='description'> content on {url}",
                recommendation="Add a compelling meta description (120–155 characters).",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify <meta name='description'> is present and non-empty.",
                page_url=url,
            )
        )
    elif len(meta_desc) < META_DESC_MIN or len(meta_desc) > META_DESC_MAX:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-meta-description-length",
                severity="Low",
                title=f"Meta description length outside optimal range ({len(meta_desc)} chars)",
                evidence=f"Description ({len(meta_desc)} chars): {meta_desc[:100]!r}",
                recommendation=(
                    f"Tune meta description to {META_DESC_MIN}–{META_DESC_MAX} characters."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm meta description length is 70–160 characters.",
                page_url=url,
            )
        )

    # 2. Canonical & Robots Directives
    canonical_tags = soup.find_all("link", attrs={"rel": lambda v: bool(v and "canonical" in v)})
    canonicals = [
        _clean_text(str(t.get("href", "")))
        for t in canonical_tags
        if isinstance(t, Tag) and _clean_text(str(t.get("href", "")))
    ]
    canonical_url = canonicals[0] if canonicals else None

    if len(canonicals) > 1:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Technical",
                rule_id="seo-multiple-canonicals",
                severity="High",
                title="Multiple canonical link tags detected",
                evidence=f"Canonicals: {canonicals[:4]}",
                recommendation="Emit exactly one <link rel='canonical'> per page.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify document <head> contains only one rel=canonical link.",
                page_url=url,
            )
        )
    elif not canonical_url:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Technical",
                rule_id="seo-missing-canonical",
                severity="Medium",
                title="Missing self-referencing canonical tag",
                evidence=f"No <link rel='canonical'> found on {url}",
                recommendation=f"Add <link rel='canonical' href='{url}' /> in <head>.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm absolute self-referencing canonical exists in <head>.",
                page_url=url,
            )
        )
    else:
        canon_parsed = urlparse(canonical_url)
        if not canon_parsed.scheme or not canon_parsed.netloc:
            findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="Technical",
                    rule_id="seo-relative-canonical",
                    severity="Medium",
                    title="Canonical URL is relative instead of absolute",
                    evidence=f"canonical={canonical_url!r}",
                    recommendation="Use a full https:// absolute URL in rel='canonical'.",
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check="Confirm canonical href begins with https://.",
                    page_url=url,
                )
            )
        elif not is_same_site_host(canon_parsed.hostname or "", site_host):
            findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="Technical",
                    rule_id="seo-cross-domain-canonical",
                    severity="High",
                    title="Canonical points to a different domain",
                    evidence=f"Page {url} canonicalizes to {canonical_url}",
                    recommendation=(
                        "Verify cross-domain canonical is intentional; otherwise point canonical "
                        "to the same-site URL."
                    ),
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check="Confirm canonical host matches site host.",
                    page_url=url,
                )
            )

    meta_robots_el = soup.find("meta", attrs={"name": re.compile(r"^robots$", re.I)})
    meta_robots = (
        _clean_text(str(meta_robots_el.get("content", ""))).lower()
        if isinstance(meta_robots_el, Tag)
        else ""
    )
    x_robots = _clean_text(lower_headers.get("x-robots-tag", "")).lower()
    combined_robots = " ".join(part for part in (meta_robots, x_robots) if part)
    is_noindex = "noindex" in combined_robots or "none" in combined_robots

    if is_noindex:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Crawlability",
                rule_id="seo-noindex-detected",
                severity="Critical" if is_homepage else "Info",
                title=(
                    "Homepage blocked from indexing via noindex"
                    if is_homepage
                    else "Page has noindex directive"
                ),
                evidence=f"meta_robots={meta_robots!r}, x_robots_tag={x_robots!r}",
                recommendation=(
                    "Remove noindex from indexable pages (essential for homepage)."
                    if is_homepage
                    else "Verify noindex is intentional for this URL."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect meta robots and X-Robots-Tag header for absence of noindex.",
                page_url=url,
            )
        )

    # 3. H1 & Heading Inventory
    h1_tags = [_clean_text(h.get_text(" ", strip=True)) for h in soup.find_all("h1")]
    non_empty_h1 = [h for h in h1_tags if h]
    if not non_empty_h1:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-missing-h1",
                severity="High",
                title="Missing primary <h1> heading",
                evidence=f"0 non-empty <h1> tags found on {url}",
                recommendation="Add one clear <h1> describing the primary page topic.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify exactly one non-empty <h1> exists in the rendered DOM.",
                page_url=url,
            )
        )
    elif len(non_empty_h1) > 1:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-multiple-h1",
                severity="Low",
                title=f"Multiple <h1> headings detected ({len(non_empty_h1)})",
                evidence=f"H1s: {non_empty_h1[:4]}",
                recommendation="Consolidate to a single primary <h1> and use <h2> for sections.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify document contains one <h1>.",
                page_url=url,
            )
        )

    # 4. Word count & Mobile viewport
    word_count = _extract_visible_word_count(soup)
    if word_count < THIN_WORD_THRESHOLD and not is_noindex and status_code == 200:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Content",
                rule_id="seo-thin-content",
                severity="Medium" if not is_homepage else "Low",
                title=f"Low visible word count ({word_count} words)",
                evidence=f"Visible body copy is {word_count} words (advisory threshold >= 250)",
                recommendation=(
                    "Ensure indexable pages provide substantive, unique prose beyond boilerplate."
                ),
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Verify visible prose word count >= 250 words where appropriate.",
                page_url=url,
            )
        )

    viewport_el = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)})
    viewport_content = (
        _clean_text(str(viewport_el.get("content", ""))).lower()
        if isinstance(viewport_el, Tag)
        else ""
    )
    if not viewport_content or "width=device-width" not in viewport_content:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Mobile",
                rule_id="seo-missing-mobile-viewport",
                severity="High",
                title="Missing or incomplete mobile viewport meta tag",
                evidence=f"viewport={viewport_content or 'absent'}",
                recommendation=(
                    "Add <meta name='viewport' content='width=device-width, initial-scale=1'>."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm viewport meta includes width=device-width.",
                page_url=url,
            )
        )

    # 5. Open Graph & Social Meta
    og_tags = {
        str(m.get("property", "")).lower(): _clean_text(str(m.get("content", "")))
        for m in soup.find_all("meta", attrs={"property": re.compile(r"^og:", re.I)})
        if isinstance(m, Tag)
    }
    missing_og = [k for k in ("og:title", "og:description", "og:image") if not og_tags.get(k)]
    if missing_og:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-incomplete-open-graph",
                severity="Low",
                title="Incomplete Open Graph social tags",
                evidence=f"Missing: {', '.join(missing_og)}",
                recommendation="Populate og:title, og:description, and og:image in <head>.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect <head> for og:title, og:description, og:image.",
                page_url=url,
            )
        )

    # 6. Images
    img_stats = classify_page_images(soup)
    if img_stats.missing_alt_content:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Images",
                rule_id="seo-images-missing-alt",
                severity="Medium",
                title=f"{len(img_stats.missing_alt_content)} content images missing alt text",
                evidence=f"Examples: {', '.join(img_stats.missing_alt_content[:5])}",
                recommendation="Add descriptive alt attributes to all informative content images.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm all non-decorative content <img> tags have descriptive alt.",
                page_url=url,
            )
        )
    if img_stats.missing_dimensions:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Images",
                rule_id="seo-images-missing-dimensions",
                severity="Low",
                title=f"{len(img_stats.missing_dimensions)} images lack width/height attributes",
                evidence=f"Examples: {', '.join(img_stats.missing_dimensions[:5])}",
                recommendation=(
                    "Specify explicit width and height attributes to prevent CLS shifts."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify <img> tags declare width and height or CSS aspect-ratio.",
                page_url=url,
            )
        )
    if img_stats.non_next_gen:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Images",
                rule_id="seo-images-non-nextgen",
                severity="Info",
                title=f"{len(img_stats.non_next_gen)} images not served in WebP/AVIF",
                evidence=f"Examples: {', '.join(img_stats.non_next_gen[:5])}",
                recommendation="Serve responsive WebP or AVIF variants via <picture> or image CDN.",
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Check Content-Type / src extensions serve image/webp or image/avif.",
                page_url=url,
            )
        )

    # 7. Links
    internal_links = 0
    external_links = 0
    generic_anchors: list[str] = []
    unsafe_blank_links = 0
    for a in soup.find_all("a", href=True):
        if not isinstance(a, Tag):
            continue
        href = _clean_text(str(a.get("href", "")))
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        resolved = urljoin(url, href)
        link_host = (urlparse(resolved).hostname or "").lower()
        if is_same_site_host(link_host, site_host):
            internal_links += 1
        else:
            external_links += 1

        anchor_txt = _clean_text(a.get_text(" ", strip=True)).lower()
        if anchor_txt in _GENERIC_ANCHORS:
            generic_anchors.append(anchor_txt)

        target_attr = str(a.get("target", "")).lower()
        rel_tokens = {r.lower() for r in (a.get("rel") or []) if isinstance(r, str)}
        if (
            target_attr == "_blank"
            and not is_same_site_host(link_host, site_host)
            and ("noopener" not in rel_tokens and "noreferrer" not in rel_tokens)
        ):
            unsafe_blank_links += 1

    if generic_anchors:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="On-Page",
                rule_id="seo-generic-anchor-text",
                severity="Low",
                title=f"{len(generic_anchors)} links use generic anchor text",
                evidence=f"Examples: {generic_anchors[:5]}",
                recommendation=(
                    "Replace generic phrases ('click here', 'read more') with descriptive anchors."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Audit <a> elements for topic-descriptive anchor text.",
                page_url=url,
            )
        )
    if unsafe_blank_links:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Technical",
                rule_id="seo-unsafe-target-blank",
                severity="Low",
                title=f"{unsafe_blank_links} external target='_blank' links missing rel='noopener'",
                evidence=f"{unsafe_blank_links} external links open new tabs without noopener",
                recommendation="Add rel='noopener noreferrer' on external target='_blank' links.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify external target='_blank' anchors include noopener.",
                page_url=url,
            )
        )

    # 8. Hreflang
    hreflangs: list[HreflangEntry] = []
    for link_el in soup.find_all("link", attrs={"rel": lambda v: bool(v and "alternate" in v)}):
        if not isinstance(link_el, Tag):
            continue
        hl = _clean_text(str(link_el.get("hreflang", "")))
        href_val = _clean_text(str(link_el.get("href", "")))
        if not hl or not href_val:
            continue
        valid, err_reason = _validate_hreflang_code(hl)
        hreflangs.append(HreflangEntry(hreflang=hl, href=href_val, valid_syntax=valid))
        if not valid and err_reason:
            findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="Hreflang",
                    rule_id="seo-invalid-hreflang-code",
                    severity="High",
                    title="Invalid hreflang language/region code",
                    evidence=err_reason,
                    recommendation=(
                        "Use valid ISO 639-1 language and ISO 3166-1 Alpha-2 region tags."
                    ),
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check="Validate all hreflang codes against ISO 639-1/3166-1.",
                    page_url=url,
                )
            )
    if hreflangs:
        codes = {e.hreflang for e in hreflangs}
        if "x-default" not in codes:
            findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="Hreflang",
                    rule_id="seo-missing-hreflang-xdefault",
                    severity="Low",
                    title="Hreflang cluster missing x-default fallback",
                    evidence=f"Declared hreflangs: {sorted(codes)}",
                    recommendation="Add <link rel='alternate' hreflang='x-default' href='...' />.",
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check=(
                        "Confirm x-default alternate link exists alongside localized alternates."
                    ),
                    page_url=url,
                )
            )
        normalized_self = normalize_crawl_url(url)
        has_self_ref = any(
            normalize_crawl_url(urljoin(url, e.href)) == normalized_self for e in hreflangs
        )
        if not has_self_ref:
            findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="Hreflang",
                    rule_id="seo-missing-self-hreflang",
                    severity="Medium",
                    title="Page missing self-referencing hreflang tag",
                    evidence=f"{url} declares hreflangs but omits itself",
                    recommendation=(
                        "Include a self-referencing <link rel='alternate' hreflang='...'>."
                    ),
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check="Confirm current URL appears in its own hreflang alternate list.",
                    page_url=url,
                )
            )

    # 9. URL Hygiene
    path = parsed_url.path or "/"
    if any(ch.isupper() for ch in path) or "_" in path:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Technical",
                rule_id="seo-url-hygiene",
                severity="Low",
                title="URL path contains uppercase letters or underscores",
                evidence=f"Path: {path}",
                recommendation="Prefer lowercase hyphenated URL slugs (e.g. /seo-guide).",
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Verify canonical URL slugs are lowercase and hyphen-delimited.",
                page_url=url,
            )
        )

    # 10. JS Rendering Gap
    if js_gap and js_gap.significant:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Rendering",
                rule_id="seo-js-rendering-gap",
                severity="High",
                title="Significant JavaScript rendering dependency detected",
                evidence="; ".join(js_gap.reasons),
                recommendation=(
                    "Serve critical title, canonical, H1, primary prose, and JSON-LD in SSR/SSG "
                    "initial HTML so crawlers and AI fetchers do not miss content."
                ),
                effort="High",
                surface="Codebase/CMS",
                verify_check=(
                    "Compare curl raw HTML against rendered DOM and confirm minimal delta."
                ),
                page_url=url,
            )
        )

    # 11. Structured Data (JSON-LD, Microdata, RDFa)
    schema_res: SchemaAnalysis = analyze_structured_data(
        html, page_url=url, is_homepage=is_homepage
    )
    findings.extend(schema_res.findings)

    # Compute clean category subscores
    onpage_findings = [f for f in findings if f.category in ("On-Page", "Content")]
    tech_findings = [
        f
        for f in findings
        if f.category in ("Technical", "Crawlability", "Mobile", "Rendering", "Hreflang")
    ]
    img_findings = [f for f in findings if f.category == "Images"]

    onpage_score = compute_deduction_score(onpage_findings)
    tech_score = compute_deduction_score(tech_findings)
    images_score = compute_deduction_score(img_findings)
    schema_score = schema_res.score

    overall_seo = round(
        (tech_score * 0.35) + (onpage_score * 0.30) + (images_score * 0.15) + (schema_score * 0.20),
        1,
    )

    return EngineResult(
        pillar="SEO",
        score=overall_seo,
        subscores={
            "technical": tech_score,
            "onpage": onpage_score,
            "images": images_score,
            "schema": schema_score,
        },
        metrics={
            "title": title or None,
            "title_length": len(title),
            "meta_description": meta_desc or None,
            "meta_description_length": len(meta_desc),
            "canonical_url": canonical_url,
            "meta_robots": meta_robots or None,
            "x_robots_tag": x_robots or None,
            "is_noindex": is_noindex,
            "h1": non_empty_h1[0] if non_empty_h1 else None,
            "h1_count": len(non_empty_h1),
            "word_count": word_count,
            "internal_links": internal_links,
            "external_links": external_links,
            "images": {
                "total": img_stats.total,
                "content": img_stats.content_images,
                "controls": img_stats.control_images,
                "decorative": img_stats.decorative_images,
                "tracking_pixels": img_stats.tracking_pixels,
                "missing_alt_content": len(img_stats.missing_alt_content),
                "missing_dimensions": len(img_stats.missing_dimensions),
            },
            "hreflang_count": len(hreflangs),
            "hreflangs": [
                {"hreflang": h.hreflang, "href": h.href, "valid": h.valid_syntax} for h in hreflangs
            ],
            "schema_types": schema_res.schema_types,
            "microdata_types": schema_res.microdata_types,
            "rdfa_present": schema_res.rdfa_present,
            "jsonld_blocks": schema_res.jsonld_blocks,
            "open_graph": og_tags,
            "has_js_gap": bool(js_gap and js_gap.significant),
        },
        findings=findings,
    )


def _coerce_severity(raw: Any) -> Severity:
    val = str(raw)
    if val in ("Critical", "High", "Medium", "Low", "Info"):
        return val  # type: ignore[return-value]
    return "Medium"


def check_hreflang_reciprocity(
    page_hreflangs: dict[str, list[HreflangEntry]],
) -> list[EngineFinding]:
    """Verify bidirectional hreflang return links (excluding x-default) across crawled pages."""
    findings: list[EngineFinding] = []
    normalized_map: dict[str, set[str]] = {}
    for page_url, entries in page_hreflangs.items():
        norm_src = normalize_crawl_url(page_url)
        normalized_map[norm_src] = {
            normalize_crawl_url(urljoin(page_url, e.href))
            for e in entries
            if e.hreflang.lower() != "x-default"
        }

    for src_url, targets in normalized_map.items():
        for target_url in targets:
            if target_url == src_url:
                continue
            if target_url in normalized_map and src_url not in normalized_map[target_url]:
                findings.append(
                    EngineFinding(
                        pillar="SEO",
                        category="Hreflang",
                        rule_id="seo-hreflang-missing-return-tag",
                        severity="High",
                        title="Missing reciprocal hreflang return tag",
                        evidence=(
                            f"{src_url} points to {target_url}, but {target_url} "
                            "does not link back"
                        ),
                        recommendation=(
                            "Ensure every alternate page includes a return hreflang link."
                        ),
                        effort="Low",
                        surface="Codebase/CMS",
                        verify_check="Verify bidirectional hreflang pairs across localized URLs.",
                        page_url=src_url,
                    )
                )
    return findings


def analyze_site_seo(
    crawl: CrawlSummary,
    page_results: dict[str, EngineResult],
    *,
    transport_findings: list[dict[str, Any]] | None = None,
    cwv: dict[str, float | None] | None = None,
) -> EngineResult:
    """Aggregate site-wide Technical SEO findings (robots, sitemaps, dupes, 4xx/5xx, CWV)."""
    findings: list[EngineFinding] = []

    # 1. Robots.txt status
    rp = crawl.robots_policy
    if rp.status == "unavailable_4xx":
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Crawlability",
                rule_id="seo-robots-missing",
                severity="Medium",
                title="robots.txt returned 4xx (not found)",
                evidence=f"HTTP {rp.http_status} at /robots.txt",
                recommendation="Publish a valid /robots.txt declaring crawl rules and Sitemap URL.",
                effort="Low",
                surface="Hosting/DNS",
                verify_check="Fetch /robots.txt and verify HTTP 200 text/plain response.",
            )
        )
    elif rp.status in ("inconclusive", "unreachable"):
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Crawlability",
                rule_id="seo-robots-inconclusive",
                severity="High",
                title=f"robots.txt fetch {rp.status}",
                evidence=rp.error or f"HTTP {rp.http_status}",
                recommendation="Ensure /robots.txt responds with HTTP 200 and is not rate-limited.",
                effort="Low",
                surface="Hosting/DNS",
                verify_check="Confirm /robots.txt returns HTTP 200 reliably.",
            )
        )
    elif rp.disallow_all_wildcard:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Crawlability",
                rule_id="seo-robots-disallow-all",
                severity="Critical",
                title="robots.txt blocks all crawlers (Disallow: /)",
                evidence="User-agent: * has Disallow: / with no Allow overrides",
                recommendation=(
                    "Update /robots.txt to allow search crawlers to access public pages."
                ),
                effort="Low",
                surface="Hosting/DNS",
                verify_check="Verify User-agent: * does not Disallow: / on production.",
            )
        )

    # 2. Sitemaps
    if not crawl.sitemaps:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Crawlability",
                rule_id="seo-sitemap-missing",
                severity="Medium",
                title="No XML sitemap discovered",
                evidence="Checked robots.txt Sitemap directives and standard /sitemap.xml probes",
                recommendation="Generate an XML sitemap and declare Sitemap: in /robots.txt.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check=(
                    "Fetch /sitemap.xml (HTTP 200) and verify Sitemap directive in robots.txt."
                ),
            )
        )

    # 3. Broken pages & Duplicate titles/descriptions across crawled pages
    titles_map: dict[str, list[str]] = {}
    descs_map: dict[str, list[str]] = {}
    hreflang_map: dict[str, list[HreflangEntry]] = {}

    for page in crawl.pages:
        if page.status_code is not None and page.status_code >= 400:
            page_sev: Severity = "Critical" if page.status_code >= 500 else "High"
            findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="Technical",
                    rule_id="seo-broken-internal-page",
                    severity=page_sev,
                    title=f"Crawled internal URL returned HTTP {page.status_code}",
                    evidence=f"{page.url} returned HTTP {page.status_code}",
                    recommendation="Fix the broken route or update internal links to a 200 target.",
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check=f"Verify {page.url} returns HTTP 200 or 301 to a live page.",
                    page_url=page.url,
                )
            )

        res = page_results.get(page.url)
        if res:
            t = res.metrics.get("title")
            if isinstance(t, str) and t:
                titles_map.setdefault(t, []).append(page.url)
            d = res.metrics.get("meta_description")
            if isinstance(d, str) and d:
                descs_map.setdefault(d, []).append(page.url)
            raw_hl = res.metrics.get("hreflangs") or []
            if raw_hl:
                hreflang_map[page.url] = [
                    HreflangEntry(
                        hreflang=str(item["hreflang"]),
                        href=str(item["href"]),
                        valid_syntax=bool(item["valid"]),
                    )
                    for item in raw_hl
                ]

    for dup_title, urls in titles_map.items():
        if len(urls) > 1:
            findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="On-Page",
                    rule_id="seo-duplicate-titles",
                    severity="Medium",
                    title=f"Duplicate <title> across {len(urls)} pages",
                    evidence=f"Title {dup_title[:70]!r} on: {', '.join(urls[:4])}",
                    recommendation="Write a unique <title> for each indexable URL.",
                    effort="Medium",
                    surface="Codebase/CMS",
                    verify_check="Confirm every indexable URL has a distinct <title>.",
                )
            )

    for dup_desc, urls in descs_map.items():
        if len(urls) > 1:
            findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="On-Page",
                    rule_id="seo-duplicate-meta-descriptions",
                    severity="Low",
                    title=f"Duplicate meta description across {len(urls)} pages",
                    evidence=f"Description {dup_desc[:70]!r} on: {', '.join(urls[:4])}",
                    recommendation="Differentiate meta descriptions per page to improve CTR.",
                    effort="Medium",
                    surface="Codebase/CMS",
                    verify_check="Confirm every indexable URL has a unique meta description.",
                )
            )

    if hreflang_map:
        findings.extend(check_hreflang_reciprocity(hreflang_map))

    # 4. Fold in transport findings if supplied
    for tf in transport_findings or []:
        findings.append(
            EngineFinding(
                pillar="SEO",
                category="Technical",
                rule_id=str(tf.get("rule_id", "transport-issue")),
                severity=_coerce_severity(tf.get("severity", "Medium")),
                title=str(tf.get("title", "Transport security issue")),
                evidence=str(tf.get("evidence", "")),
                recommendation=str(tf.get("recommendation", "")),
                effort="Low",
                surface="Hosting/DNS",
                verify_check="Re-run transport TLS & security header check.",
            )
        )

    # 5. Core Web Vitals (LCP, INP, CLS only — never FID)
    cwv_score, cwv_findings = _evaluate_cwv(cwv)
    findings.extend(cwv_findings)

    # Aggregate average page score with site-level penalty
    page_scores = [r.score for r in page_results.values() if r.score is not None]
    avg_page = sum(page_scores) / len(page_scores) if page_scores else 100.0
    site_penalty_score = compute_deduction_score(findings)
    combined_seo = round((avg_page * 0.65) + (site_penalty_score * 0.35), 1)

    return EngineResult(
        pillar="SEO",
        score=combined_seo,
        subscores={
            "page_avg": round(avg_page, 1),
            "site_technical": site_penalty_score,
            "cwv": cwv_score,
        },
        metrics={
            "pages_evaluated": len(page_results),
            "sitemaps_found": len(crawl.sitemaps),
            "duplicate_title_groups": sum(1 for u in titles_map.values() if len(u) > 1),
            "duplicate_description_groups": sum(1 for u in descs_map.values() if len(u) > 1),
            "cwv": cwv,
        },
        findings=findings,
    )
