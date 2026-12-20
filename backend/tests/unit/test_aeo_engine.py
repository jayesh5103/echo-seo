"""Unit tests for aeo_engine.py (Module 2.2)."""

from __future__ import annotations

from app.services.engines.aeo_engine import analyze_page_aeo, is_question_heading


def test_question_heading_detection() -> None:
    assert is_question_heading("What is EchoSEO?") is True
    assert is_question_heading("How does AI citability work") is True
    assert is_question_heading("EchoSEO vs Legacy Crawlers") is True
    assert is_question_heading("Overview of Pricing") is False


def test_aeo_strong_answer_ready_blog_page() -> None:
    answer_45_words = (
        " ".join(["EchoSEO audits classic SEO, AEO, GEO, and WCAG."] * 5) + " Extra clarity."
    )
    html = f"""<!DOCTYPE html>
    <html><head>
      <title>What is Answer Engine Optimization?</title>
      <script type="application/ld+json">
      {{
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "@id": "https://example.com/blog/aeo#article",
        "headline": "What is Answer Engine Optimization?",
        "author": {{"@type": "Person", "name": "Jane Doe"}},
        "datePublished": "2026-10-01",
        "sameAs": ["https://en.wikipedia.org/wiki/Search_engine_optimization"]
      }}
      </script>
    </head>
    <body>
      <h1>What is Answer Engine Optimization?</h1>
      <p>Answer Engine Optimization is the practice of structuring direct answers for AI search.</p>
      <h2>How do you structure direct answers?</h2>
      <p>{answer_45_words}</p>
      <ol><li>Write a question H2.</li><li>Follow with 40 to 60 words.</li></ol>
    </body></html>"""

    res = analyze_page_aeo(html, "https://example.com/blog/aeo")
    assert res.metrics["page_type"] == "Blog"
    assert res.metrics["question_heading_count"] == 1
    assert res.metrics["optimal_answer_count"] == 1
    assert res.metrics["has_definition_pattern"] is True
    assert res.score is not None and res.score >= 95.0
    assert res.findings == []


def test_aeo_comparison_and_missing_question_gaps() -> None:
    comp_html = """<!DOCTYPE html>
    <html><head><title>Tool A vs Tool B</title></head>
    <body>
      <h1>Tool A vs Tool B</h1>
      <p>Comparing two tools without a table or concise direct answers.</p>
      <h2>How do they differ?</h2>
      <p>Too short.</p>
    </body></html>"""

    comp_res = analyze_page_aeo(comp_html, "https://example.com/compare/a-vs-b")
    assert comp_res.metrics["page_type"] == "Comparison"
    rules = {f.rule_id for f in comp_res.findings}
    assert "aeo-answer-length-off-band" in rules
    assert "aeo-comparison-missing-table" in rules
    assert "aeo-procedural-missing-list" in rules
    assert "aeo-weak-entity-graph" in rules

    blog_no_q = """<!DOCTYPE html>
    <html><head><title>Release Notes</title></head>
    <body><h1>Release Notes</h1><h2>Summary</h2><p>General updates.</p></body></html>"""
    no_q_res = analyze_page_aeo(blog_no_q, "https://example.com/blog/release")
    assert any(f.rule_id == "aeo-missing-question-headings" for f in no_q_res.findings)
