"""WCAG 2.2 POUR (Perceivable, Operable, Understandable, Robust) Accessibility Engine."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup, Tag

from app.services.engines.seo_engine import classify_page_images
from app.services.engines.types import EngineFinding, EngineResult, compute_deduction_score

_WS_RE = re.compile(r"\s+")
_RGB_RE = re.compile(
    r"rgba?\(\s*(\d+(?:\.\d+)?)\s*[,\s]\s*(\d+(?:\.\d+)?)\s*[,\s]\s*(\d+(?:\.\d+)?)"
    r"(?:\s*[,/]\s*(\d*(?:\.\d+)?%?))?\s*\)",
    re.IGNORECASE,
)
_HEX_RE = re.compile(r"^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$", re.IGNORECASE)
_BCP47_RE = re.compile(r"^[a-z]{2,3}(?:-[a-zA-Z0-9]{2,8})*$")
_SKIPPABLE_INPUT_TYPES = frozenset({"hidden", "submit", "reset", "button", "image"})
_INTERACTIVE_A11Y_ROLES = frozenset({"button", "link", "textbox", "combobox", "checkbox", "radio"})

RGBA = tuple[int, int, int, float]
RGB = tuple[int, int, int]


def _clean(raw: str | None) -> str:
    return _WS_RE.sub(" ", raw or "").strip()


def parse_css_color(value: str) -> RGBA | None:
    """Parse hex (`#RGB`, `#RRGGBB`, `#RRGGBBAA`) or `rgb(...)` / `rgba(...)` string."""
    s = value.strip()
    if not s or s.lower() == "transparent":
        return (0, 0, 0, 0.0)

    hex_m = _HEX_RE.match(s)
    if hex_m:
        h = hex_m.group(1)
        if len(h) in (3, 4):
            r = int(h[0] * 2, 16)
            g = int(h[1] * 2, 16)
            b = int(h[2] * 2, 16)
            a = int(h[3] * 2, 16) / 255.0 if len(h) == 4 else 1.0
            return (r, g, b, a)
        r = int(h[0:2], 16)
        g = int(h[2:4], 16)
        b = int(h[4:6], 16)
        a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return (r, g, b, a)

    rgb_m = _RGB_RE.match(s)
    if rgb_m:
        r = max(0, min(255, round(float(rgb_m.group(1)))))
        g = max(0, min(255, round(float(rgb_m.group(2)))))
        b = max(0, min(255, round(float(rgb_m.group(3)))))
        raw_a = rgb_m.group(4)
        if raw_a is None:
            a = 1.0
        elif raw_a.endswith("%"):
            a = max(0.0, min(1.0, float(raw_a[:-1]) / 100.0))
        else:
            a = max(0.0, min(1.0, float(raw_a)))
        return (r, g, b, a)

    return None


def alpha_blend(fg: RGBA, bg: RGB) -> RGB:
    """Alpha-composite foreground RGBA over opaque background RGB."""
    a = fg[3]
    if a >= 1.0:
        return (fg[0], fg[1], fg[2])
    if a <= 0.0:
        return bg
    r = round(fg[0] * a + bg[0] * (1.0 - a))
    g = round(fg[1] * a + bg[1] * (1.0 - a))
    b = round(fg[2] * a + bg[2] * (1.0 - a))
    return (r, g, b)


def composite_bg_stack(bg_stack: list[str], canvas: RGB = (255, 255, 255)) -> RGB:
    """Composite ancestor background colors (innermost-first) over opaque canvas."""
    current = canvas
    for raw_color in reversed(bg_stack):
        parsed = parse_css_color(raw_color)
        if parsed is not None:
            current = alpha_blend(parsed, current)
    return current


def relative_luminance(rgb: RGB) -> float:
    """Compute WCAG 2.2 relative luminance (0.0 to 1.0)."""

    def _linearize(channel_8bit: int) -> float:
        srgb = channel_8bit / 255.0
        return srgb / 12.92 if srgb <= 0.04045 else ((srgb + 0.055) / 1.055) ** 2.4

    r_lin = _linearize(rgb[0])
    g_lin = _linearize(rgb[1])
    b_lin = _linearize(rgb[2])
    return 0.2126 * r_lin + 0.7152 * g_lin + 0.0722 * b_lin


def contrast_ratio(fg: RGB, bg: RGB) -> float:
    """Compute WCAG 2.2 contrast ratio between two opaque RGB colors (1.0 to 21.0)."""
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def is_large_text(font_size_px: float, font_weight: str | int) -> bool:
    """WCAG large text: >= 24px (18pt) or >= 18.66px (14pt) bold."""
    if font_size_px >= 24.0:
        return True
    weight_str = str(font_weight).strip().lower()
    is_bold = weight_str in ("bold", "bolder") or (weight_str.isdigit() and int(weight_str) >= 700)
    return font_size_px >= 18.66 and is_bold


def evaluate_text_contrast_samples(
    samples: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate visible text node samples for WCAG AA and AAA contrast compliance."""
    checked = 0
    aa_failures: list[dict[str, Any]] = []
    aaa_advisories: list[dict[str, Any]] = []

    for item in samples:
        fg_raw = str(item.get("color", ""))
        fg_parsed = parse_css_color(fg_raw)
        if fg_parsed is None:
            continue
        bg_stack = [str(x) for x in (item.get("bgStack") or [])]
        effective_bg = composite_bg_stack(bg_stack)
        effective_fg = alpha_blend(fg_parsed, effective_bg)
        ratio = contrast_ratio(effective_fg, effective_bg)

        font_px = float(item.get("fontSizePx") or 16.0)
        font_weight = str(item.get("fontWeight") or "400")
        large = is_large_text(font_px, font_weight)
        aa_req = 3.0 if large else 4.5
        aaa_req = 4.5 if large else 7.0
        checked += 1

        entry = {
            "tag": str(item.get("tag", "text")),
            "text": str(item.get("text", ""))[:50],
            "ratio": ratio,
            "required_aa": aa_req,
            "fg": f"rgb{effective_fg}",
            "bg": f"rgb{effective_bg}",
            "large": large,
        }
        if ratio < aa_req:
            aa_failures.append(entry)
        elif ratio < aaa_req:
            aaa_advisories.append(entry)

    return {
        "checked": checked,
        "aa_failure_count": len(aa_failures),
        "aaa_advisory_count": len(aaa_advisories),
        "aa_failures": aa_failures[:15],
    }


def _audit_accessibility_tree(tree: dict[str, Any] | None) -> list[dict[str, str]]:
    """Walk Playwright accessibility tree snapshot to detect unnamed interactive nodes."""
    if not tree:
        return []
    unnamed: list[dict[str, str]] = []
    stack: list[dict[str, Any]] = [tree]
    while stack:
        node = stack.pop()
        role = str(node.get("role", "")).lower()
        name = _clean(str(node.get("name", "")))
        if role in _INTERACTIVE_A11Y_ROLES and not name:
            unnamed.append({"role": role})
        for child in node.get("children") or []:
            if isinstance(child, dict):
                stack.append(child)
    return unnamed[:25]


def analyze_page_wcag(
    html: str,
    url: str,
    *,
    desktop_telemetry: dict[str, Any] | None = None,
    mobile_telemetry: dict[str, Any] | None = None,
    accessibility_tree: dict[str, Any] | None = None,
) -> EngineResult:
    """Run full WCAG 2.2 A/AA/AAA POUR audit combining HTML DOM and Playwright telemetry."""
    soup = BeautifulSoup(html, "lxml")
    findings: list[EngineFinding] = []

    # ------------------------------------------------------------------
    # 1. PERCEIVABLE
    # ------------------------------------------------------------------
    img_stats = classify_page_images(soup)
    if img_stats.missing_alt_controls:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Perceivable",
                rule_id="wcag-1.1.1-control-img-alt",
                severity="Critical",
                wcag_level="A",
                title=(
                    f"{len(img_stats.missing_alt_controls)} interactive control images "
                    "lack accessible name"
                ),
                evidence=(
                    "Unnamed <a>/<button> images: "
                    f"{', '.join(img_stats.missing_alt_controls[:5])}"
                ),
                recommendation=(
                    "Provide descriptive alt text on images inside links/buttons, or set "
                    "aria-label on the parent <a>/<button>."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify every linked/button <img> has a non-empty accessible name.",
                page_url=url,
            )
        )
    if img_stats.missing_alt_content:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Perceivable",
                rule_id="wcag-1.1.1-content-img-alt",
                severity="High",
                wcag_level="A",
                title=f"{len(img_stats.missing_alt_content)} informative images missing alt text",
                evidence=f"Examples: {', '.join(img_stats.missing_alt_content[:5])}",
                recommendation="Add concise alt text (or alt='' if purely decorative).",
                effort="Low",
                surface="Codebase/CMS",
                verify_check=(
                    "Confirm all informative <img> elements have descriptive alt attributes."
                ),
                page_url=url,
            )
        )

    # Heading hierarchy & landmarks
    heading_levels = [
        int(tag.name[1])
        for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])
        if isinstance(tag, Tag)
    ]
    skipped_jumps: list[str] = []
    for prev, curr in zip(heading_levels, heading_levels[1:], strict=False):
        if curr > prev + 1:
            skipped_jumps.append(f"h{prev}->h{curr}")
    if skipped_jumps:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Perceivable",
                rule_id="wcag-1.3.1-heading-order",
                severity="Medium",
                wcag_level="A",
                title="Skipped heading levels in document outline",
                evidence=f"Heading jumps: {', '.join(skipped_jumps[:6])}",
                recommendation="Maintain sequential heading levels (h1 -> h2 -> h3) without skips.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect DOM heading outline for sequential nesting.",
                page_url=url,
            )
        )

    has_main = soup.find("main") is not None or soup.find(attrs={"role": "main"}) is not None
    has_nav = soup.find("nav") is not None or soup.find(attrs={"role": "navigation"}) is not None
    if not has_main:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Perceivable",
                rule_id="wcag-1.3.1-missing-main-landmark",
                severity="Medium",
                wcag_level="A",
                title="Missing <main> landmark region",
                evidence="No <main> element or role='main' found",
                recommendation="Wrap primary page content in a single <main> landmark.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm document exposes a <main> landmark.",
                page_url=url,
            )
        )

    # Video captions
    uncaptioned_videos = 0
    for video in soup.find_all("video"):
        if not isinstance(video, Tag):
            continue
        has_track = any(
            str(tr.get("kind", "")).lower() in ("captions", "subtitles", "")
            for tr in video.find_all("track")
            if isinstance(tr, Tag)
        )
        if not has_track:
            uncaptioned_videos += 1
    if uncaptioned_videos:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Perceivable",
                rule_id="wcag-1.2.2-video-captions",
                severity="High",
                wcag_level="A",
                title=f"{uncaptioned_videos} <video> elements missing caption <track>",
                evidence=f"{uncaptioned_videos} <video> tags lack <track kind='captions'>",
                recommendation="Add synchronized WebVTT <track kind='captions'> to video elements.",
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Verify <video> tags include captions tracks.",
                page_url=url,
            )
        )

    # Viewport zoom lock
    viewport_el = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)})
    vp_raw = (
        _clean(str(viewport_el.get("content", ""))).lower()
        if isinstance(viewport_el, Tag)
        else ""
    )
    if "user-scalable=no" in vp_raw or "user-scalable=0" in vp_raw or "maximum-scale=1" in vp_raw:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Perceivable",
                rule_id="wcag-1.4.4-viewport-zoom-disabled",
                severity="High",
                wcag_level="AA",
                title="Viewport meta disables pinch-to-zoom",
                evidence=f"viewport={vp_raw!r}",
                recommendation="Remove user-scalable=no and maximum-scale=1 to allow >=200% zoom.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm viewport meta permits user scaling up to at least 200%.",
                page_url=url,
            )
        )

    # Contrast & Reflow (from Playwright telemetry when available)
    contrast_summary: dict[str, Any] = {
        "checked": 0,
        "aa_failure_count": 0,
        "aaa_advisory_count": 0,
    }
    text_samples = (desktop_telemetry or {}).get("textSamples") or (mobile_telemetry or {}).get(
        "textSamples"
    )
    if isinstance(text_samples, list) and text_samples:
        contrast_summary = evaluate_text_contrast_samples(text_samples)
        if contrast_summary["aa_failure_count"] > 0:
            ex = contrast_summary["aa_failures"][0]
            findings.append(
                EngineFinding(
                    pillar="WCAG",
                    category="Perceivable",
                    rule_id="wcag-1.4.3-contrast-aa",
                    severity="High",
                    wcag_level="AA",
                    title=(
                        f"{contrast_summary['aa_failure_count']} text nodes fail WCAG AA contrast"
                    ),
                    evidence=(
                        f"Example <{ex['tag']}> {ex['text']!r}: ratio {ex['ratio']}:1 "
                        f"(needs >= {ex['required_aa']}:1; fg={ex['fg']} on bg={ex['bg']})"
                    ),
                    recommendation=(
                        "Increase foreground/background contrast to >= 4.5:1 (or >= 3.0:1 for "
                        "large text >= 18pt / 14pt bold)."
                    ),
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check="Re-check computed text contrast ratio >= 4.5:1 AA.",
                    page_url=url,
                )
            )

    if mobile_telemetry and mobile_telemetry.get("hasHorizontalOverflow"):
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Perceivable",
                rule_id="wcag-1.4.10-mobile-reflow",
                severity="High",
                wcag_level="AA",
                title="Horizontal overflow detected at 375px mobile viewport",
                evidence="documentElement.scrollWidth exceeds innerWidth (375px)",
                recommendation=(
                    "Fix fixed-width containers so content reflows cleanly at 320–375px."
                ),
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Verify zero horizontal scroll at 375px width.",
                page_url=url,
            )
        )

    # ------------------------------------------------------------------
    # 2. OPERABLE
    # ------------------------------------------------------------------
    non_semantic_clickable = 0
    for el in soup.find_all(["div", "span", "p", "li"]):
        if not isinstance(el, Tag):
            continue
        if el.has_attr("onclick"):
            has_role = el.get("role") in ("button", "link", "menuitem", "tab")
            has_tabindex = el.has_attr("tabindex")
            has_key = (
                el.has_attr("onkeydown") or el.has_attr("onkeyup") or el.has_attr("onkeypress")
            )
            if not (has_role and has_tabindex and has_key):
                non_semantic_clickable += 1
    if non_semantic_clickable:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Operable",
                rule_id="wcag-2.1.1-non-keyboard-clickable",
                severity="High",
                wcag_level="A",
                title=(
                    f"{non_semantic_clickable} non-semantic elements have onclick "
                    "without keyboard support"
                ),
                evidence=(
                    f"{non_semantic_clickable} <div>/<span>/<p> elements use onclick "
                    "without role/tabindex/key handler"
                ),
                recommendation=(
                    "Use native <button> or <a href> elements instead of clickable <div>/<span>."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Tab through interactive controls using keyboard only.",
                page_url=url,
            )
        )

    positive_tabindex = [
        el for el in soup.find_all(attrs={"tabindex": True})
        if isinstance(el, Tag) and str(el.get("tabindex", "")).strip().lstrip("-").isdigit()
        and int(str(el.get("tabindex", "0")).strip()) > 0
    ]
    if positive_tabindex:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Operable",
                rule_id="wcag-2.4.3-positive-tabindex",
                severity="Medium",
                wcag_level="A",
                title=f"{len(positive_tabindex)} elements use positive tabindex (> 0)",
                evidence=f"{len(positive_tabindex)} elements override natural DOM focus order",
                recommendation="Use tabindex='0' or native semantic order instead of tabindex > 0.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify no DOM elements specify tabindex > 0.",
                page_url=url,
            )
        )

    # Skip link check
    first_links = soup.find_all("a", href=True)[:5]
    has_skip_link = any(
        isinstance(a, Tag) and str(a.get("href", "")).startswith("#") and (
            "skip" in _clean(a.get_text(" ", strip=True)).lower()
            or "main" in str(a.get("href", "")).lower()
            or "content" in str(a.get("href", "")).lower()
        )
        for a in first_links
    )
    if not has_skip_link and has_nav:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Operable",
                rule_id="wcag-2.4.1-missing-skip-link",
                severity="Low",
                wcag_level="A",
                title="No skip-to-main-content link detected",
                evidence="First 5 links do not include a skip link targeting #main/#content",
                recommendation=(
                    "Add an accessible 'Skip to main content' link as the first focusable element."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Press Tab once on page load and confirm skip link receives focus.",
                page_url=url,
            )
        )

    # Focus outline suppression & reduced motion in inline CSS
    style_text = "\n".join(
        (s.string or s.get_text() or "") for s in soup.find_all("style") if isinstance(s, Tag)
    )
    if re.search(r":focus\s*\{[^}]*outline\s*:\s*(?:none|0)\b", style_text, re.I) and (
        ":focus-visible" not in style_text
    ):
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Operable",
                rule_id="wcag-2.4.7-focus-outline-suppressed",
                severity="High",
                wcag_level="AA",
                title="CSS suppresses :focus outline without :focus-visible replacement",
                evidence="Inline stylesheet sets outline: none/0 on :focus without :focus-visible",
                recommendation="Restore visible focus indicators using :focus-visible outlines.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify keyboard focus ring is clearly visible on all controls.",
                page_url=url,
            )
        )

    has_reduced_motion = "prefers-reduced-motion" in style_text
    if ("@keyframes" in style_text or "animation:" in style_text) and not has_reduced_motion:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Operable",
                rule_id="wcag-2.3.3-missing-reduced-motion",
                severity="Info",
                wcag_level="AAA",
                title="CSS animations lack @media (prefers-reduced-motion) rule",
                evidence="Inline styles define animations without prefers-reduced-motion override",
                recommendation=(
                    "Wrap non-essential animations with @media (prefers-reduced-motion: reduce)."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Check CSS includes prefers-reduced-motion media query.",
                page_url=url,
            )
        )

    # Touch target sizes (WCAG 2.2 SC 2.5.8 AA >= 24x24 CSS px)
    telemetry = mobile_telemetry or desktop_telemetry or {}
    small_targets = telemetry.get("smallTargets") or []
    comfortable_targets = telemetry.get("comfortableTargets") or []
    if small_targets:
        ex_t = small_targets[0]
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Operable",
                rule_id="wcag-2.5.8-target-size-aa",
                severity="High",
                wcag_level="AA",
                title=f"{len(small_targets)} interactive controls smaller than 24x24 CSS px",
                evidence=(
                    f"Smallest example: <{ex_t.get('tag')}> {ex_t.get('label')!r} "
                    f"({ex_t.get('width')}x{ex_t.get('height')}px)"
                ),
                recommendation=(
                    "Increase interactive target hit areas to >= 24x24 CSS px "
                    "(44x44px recommended)."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify bounding box >= 24x24 CSS px at 375px and 1440px viewports.",
                page_url=url,
            )
        )
    elif comfortable_targets:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Operable",
                rule_id="wcag-2.5.5-target-size-comfort",
                severity="Info",
                wcag_level="AAA",
                title=(
                    f"{len(comfortable_targets)} targets pass AA (24px) "
                    "but are under 44x44px comfort"
                ),
                evidence=f"Count between 24px and 43px: {len(comfortable_targets)}",
                recommendation=(
                    "Optional comfort improvement: enlarge key touch targets to >= 44x44px."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify primary touch targets >= 44x44px on mobile.",
                page_url=url,
            )
        )

    # ------------------------------------------------------------------
    # 3. UNDERSTANDABLE
    # ------------------------------------------------------------------
    html_tag = soup.find("html")
    lang_val = _clean(str(html_tag.get("lang", ""))) if isinstance(html_tag, Tag) else ""
    if not lang_val or not _BCP47_RE.match(lang_val):
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Understandable",
                rule_id="wcag-3.1.1-html-lang",
                severity="High",
                wcag_level="A",
                title="Missing or invalid <html lang> attribute",
                evidence=f"Observed lang={lang_val or 'absent'!r}",
                recommendation=(
                    "Set a valid BCP-47 language tag on <html> (e.g., <html lang='en'>)."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm <html lang='...'> declares a valid language tag.",
                page_url=url,
            )
        )

    # Form labels
    label_for_ids = {
        str(lbl.get("for", "")).strip()
        for lbl in soup.find_all("label")
        if isinstance(lbl, Tag) and lbl.get("for")
    }
    unlabeled_controls: list[str] = []
    for ctrl in soup.find_all(["input", "select", "textarea"]):
        if not isinstance(ctrl, Tag):
            continue
        if ctrl.name == "input" and str(ctrl.get("type", "text")).lower() in _SKIPPABLE_INPUT_TYPES:
            continue
        ctrl_id = str(ctrl.get("id", "")).strip()
        has_label = (
            (ctrl_id and ctrl_id in label_for_ids)
            or ctrl.find_parent("label") is not None
            or bool(_clean(str(ctrl.get("aria-label", ""))))
            or bool(_clean(str(ctrl.get("aria-labelledby", ""))))
            or bool(_clean(str(ctrl.get("title", ""))))
        )
        if not has_label:
            unlabeled_controls.append(ctrl.name + (f"#{ctrl_id}" if ctrl_id else ""))
    if unlabeled_controls:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Understandable",
                rule_id="wcag-3.3.2-unlabeled-form-controls",
                severity="High",
                wcag_level="A",
                title=f"{len(unlabeled_controls)} form controls lack accessible labels",
                evidence=f"Unlabeled controls: {', '.join(unlabeled_controls[:6])}",
                recommendation=(
                    "Associate every input/select/textarea with a <label for='...'> or aria-label."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm every visible form control has an accessible label.",
                page_url=url,
            )
        )

    # ------------------------------------------------------------------
    # 4. ROBUST
    # ------------------------------------------------------------------
    seen_ids: set[str] = set()
    dup_ids: set[str] = set()
    for tag in soup.find_all(attrs={"id": True}):
        if not isinstance(tag, Tag):
            continue
        el_id = str(tag.get("id", "")).strip()
        if not el_id:
            continue
        if el_id in seen_ids:
            dup_ids.add(el_id)
        seen_ids.add(el_id)
    if dup_ids:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Robust",
                rule_id="wcag-4.1.1-duplicate-ids",
                severity="Medium",
                wcag_level="A",
                title=f"{len(dup_ids)} duplicate DOM id values detected",
                evidence=f"Duplicate IDs: {', '.join(sorted(dup_ids)[:6])}",
                recommendation="Ensure every DOM id attribute is unique across the document.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Validate all DOM id values are unique.",
                page_url=url,
            )
        )

    unnamed_buttons = 0
    for btn in soup.find_all("button"):
        if not isinstance(btn, Tag):
            continue
        has_name = bool(
            _clean(btn.get_text(" ", strip=True))
            or _clean(str(btn.get("aria-label", "")))
            or _clean(str(btn.get("aria-labelledby", "")))
            or _clean(str(btn.get("title", "")))
            or any(
                isinstance(img, Tag) and _clean(str(img.get("alt", "")))
                for img in btn.find_all("img")
            )
        )
        if not has_name:
            unnamed_buttons += 1
    if unnamed_buttons:
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Robust",
                rule_id="wcag-4.1.2-unnamed-buttons",
                severity="High",
                wcag_level="A",
                title=f"{unnamed_buttons} <button> controls have no accessible name",
                evidence=f"{unnamed_buttons} <button> elements lack visible text or aria-label",
                recommendation="Add visible text or aria-label to every icon/action button.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify every <button> exposes a non-empty accessible name.",
                page_url=url,
            )
        )

    unnamed_a11y_nodes = _audit_accessibility_tree(accessibility_tree)
    if unnamed_a11y_nodes:
        roles = sorted({n["role"] for n in unnamed_a11y_nodes})
        findings.append(
            EngineFinding(
                pillar="WCAG",
                category="Robust",
                rule_id="wcag-4.1.2-a11y-tree-unnamed-controls",
                severity="Critical",
                wcag_level="A",
                title=(
                    f"{len(unnamed_a11y_nodes)} interactive accessibility-tree nodes "
                    "have no name"
                ),
                evidence=f"Unnamed roles in accessibility tree: {', '.join(roles)}",
                recommendation=(
                    "Ensure every interactive ARIA/DOM control computes a valid accessible name."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect Playwright/DevTools accessibility tree for empty names.",
                page_url=url,
            )
        )

    # Subscores across POUR
    p_score = compute_deduction_score([f for f in findings if f.category == "Perceivable"])
    o_score = compute_deduction_score([f for f in findings if f.category == "Operable"])
    u_score = compute_deduction_score([f for f in findings if f.category == "Understandable"])
    r_score = compute_deduction_score([f for f in findings if f.category == "Robust"])

    overall_wcag = round(
        (p_score * 0.30) + (o_score * 0.30) + (u_score * 0.20) + (r_score * 0.20),
        1,
    )

    aa_failures = sum(1 for f in findings if f.wcag_level in ("A", "AA") and f.severity != "Info")

    return EngineResult(
        pillar="WCAG",
        score=overall_wcag,
        subscores={
            "perceivable": p_score,
            "operable": o_score,
            "understandable": u_score,
            "robust": r_score,
        },
        metrics={
            "aa_failure_count": aa_failures,
            "contrast": contrast_summary,
            "small_targets_count": len(small_targets),
            "comfortable_targets_count": len(comfortable_targets),
            "unnamed_a11y_nodes": len(unnamed_a11y_nodes),
            "has_main_landmark": has_main,
            "has_skip_link": has_skip_link,
            "lang": lang_val or None,
        },
        findings=findings,
    )
