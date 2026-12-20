"""Unit tests for wcag_engine.py (Module 2.4)."""

from __future__ import annotations

from app.services.engines.wcag_engine import (
    alpha_blend,
    analyze_page_wcag,
    composite_bg_stack,
    contrast_ratio,
    evaluate_text_contrast_samples,
    parse_css_color,
)


def test_wcag_contrast_and_alpha_blending_math() -> None:
    assert contrast_ratio((0, 0, 0), (255, 255, 255)) == 21.0
    # #777777 on #FFFFFF = 4.48:1 (fails AA normal 4.5:1, passes AA large 3.0:1)
    gray = parse_css_color("#777")
    assert gray == (119, 119, 119, 1.0)
    assert contrast_ratio((119, 119, 119), (255, 255, 255)) == 4.48

    # Alpha blending translucent white text over dark glass (#131018)
    fg = parse_css_color("rgba(255, 255, 255, 0.5)")
    assert fg is not None
    blended = alpha_blend(fg, (19, 16, 24))
    assert blended == (137, 136, 140)
    bg = composite_bg_stack(["rgba(19, 16, 24, 0.9)"], canvas=(0, 0, 0))
    assert bg == (17, 14, 22)

    samples = [
        {
            "tag": "p",
            "text": "Low contrast gray",
            "color": "#777777",
            "bgStack": ["#ffffff"],
            "fontSizePx": 16,
            "fontWeight": "400",
        },
        {
            "tag": "h2",
            "text": "Large gray passes AA",
            "color": "#777777",
            "bgStack": ["#ffffff"],
            "fontSizePx": 24,
            "fontWeight": "400",
        },
    ]
    res = evaluate_text_contrast_samples(samples)
    assert res["checked"] == 2
    assert res["aa_failure_count"] == 1
    assert res["aaa_advisory_count"] == 1


def test_wcag_clean_accessible_page() -> None:
    html = """<!DOCTYPE html>
    <html lang="en">
    <head>
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>Accessible Page</title>
    </head>
    <body>
      <a href="#main-content">Skip to main content</a>
      <header><nav><a href="/docs">Docs</a></nav></header>
      <main id="main-content">
        <h1>Heading One</h1>
        <h2>Heading Two</h2>
        <img src="/logo.svg" alt="EchoSEO logo" width="40" height="40" />
        <img src="/pixel.gif" width="1" height="1" />
        <form aria-label="Newsletter">
          <label for="email">Email</label>
          <input id="email" type="email" />
          <button type="submit">Subscribe</button>
        </form>
      </main>
    </body>
    </html>"""
    res = analyze_page_wcag(
        html,
        "https://example.com/",
        desktop_telemetry={
            "textSamples": [
                {
                    "tag": "p",
                    "text": "High contrast",
                    "color": "#ffffff",
                    "bgStack": ["#131018"],
                    "fontSizePx": 16,
                    "fontWeight": "400",
                }
            ],
            "smallTargets": [],
            "comfortableTargets": [],
        },
        mobile_telemetry={"hasHorizontalOverflow": False, "smallTargets": []},
        accessibility_tree={
            "role": "WebArea",
            "children": [{"role": "button", "name": "Subscribe"}],
        },
    )
    assert res.score == 100.0
    assert res.metrics["aa_failure_count"] == 0
    assert res.findings == []


def test_wcag_detects_pour_failures_and_touch_targets() -> None:
    bad_html = """<!DOCTYPE html>
    <html>
    <head>
      <meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no" />
      <style>button:focus { outline: none; } @keyframes pulse { 0% { opacity: 1; } }</style>
    </head>
    <body>
      <nav><a href="/home">Home</a></nav>
      <h1>Main</h1><h3>Skipped H2</h3>
      <a href="/go"><img src="/icon.png" /></a>
      <img src="/chart.png" />
      <video src="/demo.mp4"></video>
      <div onclick="doWork()">Fake button</div>
      <span tabindex="3">Positive tab</span>
      <form><input id="dup" type="text" /><button type="submit"></button></form>
      <div id="dup">Duplicate ID</div>
    </body>
    </html>"""
    res = analyze_page_wcag(
        bad_html,
        "https://example.com/",
        desktop_telemetry={
            "textSamples": [
                {
                    "tag": "p",
                    "text": "Fails AA",
                    "color": "#999999",
                    "bgStack": ["#ffffff"],
                    "fontSizePx": 14,
                    "fontWeight": "400",
                }
            ],
        },
        mobile_telemetry={
            "hasHorizontalOverflow": True,
            "smallTargets": [{"tag": "a", "label": "x", "width": 23, "height": 24}],
        },
        accessibility_tree={"role": "WebArea", "children": [{"role": "button", "name": ""}]},
    )
    rules = {f.rule_id for f in res.findings}
    assert "wcag-1.1.1-control-img-alt" in rules
    assert "wcag-1.1.1-content-img-alt" in rules
    assert "wcag-1.3.1-heading-order" in rules
    assert "wcag-1.3.1-missing-main-landmark" in rules
    assert "wcag-1.2.2-video-captions" in rules
    assert "wcag-1.4.4-viewport-zoom-disabled" in rules
    assert "wcag-1.4.3-contrast-aa" in rules
    assert "wcag-1.4.10-mobile-reflow" in rules
    assert "wcag-2.1.1-non-keyboard-clickable" in rules
    assert "wcag-2.4.3-positive-tabindex" in rules
    assert "wcag-2.4.1-missing-skip-link" in rules
    assert "wcag-2.4.7-focus-outline-suppressed" in rules
    assert "wcag-2.3.3-missing-reduced-motion" in rules
    assert "wcag-2.5.8-target-size-aa" in rules
    assert "wcag-3.1.1-html-lang" in rules
    assert "wcag-3.3.2-unlabeled-form-controls" in rules
    assert "wcag-4.1.1-duplicate-ids" in rules
    assert "wcag-4.1.2-unnamed-buttons" in rules
    assert "wcag-4.1.2-a11y-tree-unnamed-controls" in rules
    assert res.subscores["perceivable"] is not None and res.subscores["perceivable"] < 30.0
    assert res.score is not None and res.score < 60.0
