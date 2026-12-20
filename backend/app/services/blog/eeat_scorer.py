"""Blog E-E-A-T (Who/How/Why), Readability, AEO & Pre-Publish Gate evaluator."""

from __future__ import annotations

import json
import re
from typing import Any

from app.services.blog.humanizer import strip_invisible_watermarks
from app.services.engines.aeo_engine import is_question_heading

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
_WORD_RE = re.compile(r"[A-Za-z0-9']+")
_FIRST_PERSON_RE = re.compile(
    r"\b(we tested|we measured|we audited|our team|in my experience|i tested|i built)\b",
    re.IGNORECASE,
)
_CITATION_RE = re.compile(r"https?://|\[[^\]]+\]\(https?://|\b\d+(?:\.\d+)?%")
_SYLLABLE_GROUP_RE = re.compile(r"[aeiouy]+", re.IGNORECASE)


def _count_syllables(word: str) -> int:
    w = word.lower().strip(".,!?;:\"'()")
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    groups = _SYLLABLE_GROUP_RE.findall(w)
    return max(1, len(groups))


def compute_readability(text: str) -> dict[str, float]:
    """Compute Flesch Reading Ease and Flesch-Kincaid Grade Level (pure Python)."""
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if len(s.strip().split()) >= 2]
    words = _WORD_RE.findall(text)
    if not words or not sentences:
        return {"flesch_reading_ease": 0.0, "fk_grade_level": 0.0, "word_count": float(len(words))}
    syllables = sum(_count_syllables(w) for w in words)
    wps = len(words) / len(sentences)
    spw = syllables / len(words)
    ease = round(max(0.0, min(100.0, 206.835 - 1.015 * wps - 84.6 * spw)), 1)
    grade = round(max(0.0, 0.39 * wps + 11.8 * spw - 15.59), 1)
    return {
        "flesch_reading_ease": ease,
        "fk_grade_level": grade,
        "word_count": float(len(words)),
    }


def evaluate_draft(
    *,
    title: str,
    markdown_body: str,
    meta_description: str | None = None,
    author_name: str | None = None,
    target_keyword: str | None = None,
    target_url: str | None = None,
) -> dict[str, Any]:
    """Evaluate E-E-A-T (Who/How/Why), AEO direct-answer readiness, and Pre-Publish Gate."""
    _, wm_count = strip_invisible_watermarks(markdown_body)
    headings = [
        (len(m.group(1)), m.group(2).strip(), m.end())
        for m in _MD_HEADING_RE.finditer(markdown_body)
    ]
    h1_headings = [h for h in headings if h[0] == 1]
    h2_h3 = [h for h in headings if h[0] in (2, 3)]
    question_headings = [h for h in h2_h3 if is_question_heading(h[1])]

    # Extract intro paragraph / post-question paragraphs
    paragraphs = [
        p.strip()
        for p in re.split(r"\n\s*\n", markdown_body)
        if p.strip() and not p.strip().startswith("#")
    ]
    intro_words = len(_WORD_RE.findall(paragraphs[0])) if paragraphs else 0
    intro_optimal = 35 <= intro_words <= 75

    links = _MD_LINK_RE.findall(markdown_body)
    internal_links = [
        href for _, href in links if href.startswith("/") or (target_url and target_url in href)
    ]
    external_links = [href for _, href in links if href.startswith(("http://", "https://"))]

    images = _MD_IMAGE_RE.findall(markdown_body)
    missing_alt_images = [src for alt, src in images if not alt.strip()]

    # Who / How / Why E-E-A-T signals
    has_who = bool(author_name and author_name.strip()) or bool(
        _FIRST_PERSON_RE.search(markdown_body)
    )
    has_how = len(_CITATION_RE.findall(markdown_body)) >= 2 or len(external_links) >= 1
    has_why = intro_optimal or len(question_headings) >= 1

    eeat_points = 40.0
    if has_who:
        eeat_points += 20.0
    if has_how:
        eeat_points += 20.0
    if has_why:
        eeat_points += 20.0
    eeat_score = round(min(100.0, eeat_points), 1)

    # AEO readiness score
    aeo_score = 35.0
    if question_headings:
        aeo_score += 30.0
    if intro_optimal:
        aeo_score += 20.0
    if re.search(r"^\s*[-*1]\s+", markdown_body, re.MULTILINE) or "|" in markdown_body:
        aeo_score += 15.0
    aeo_score = round(min(100.0, aeo_score), 1)

    readability = compute_readability(markdown_body)
    kw_present = (
        target_keyword.lower() in (title + " " + markdown_body[:400]).lower()
        if target_keyword
        else True
    )

    checks = [
        {
            "id": "title-length",
            "label": "SEO Title length (30–60 chars)",
            "passed": 30 <= len(title.strip()) <= 60,
            "detail": f"{len(title.strip())} characters",
        },
        {
            "id": "meta-description",
            "label": "Meta description length (70–160 chars)",
            "passed": bool(meta_description and 70 <= len(meta_description.strip()) <= 160),
            "detail": f"{len((meta_description or '').strip())} characters",
        },
        {
            "id": "single-h1",
            "label": "Single H1 or explicit post title",
            "passed": len(h1_headings) <= 1,
            "detail": f"{len(h1_headings)} H1 tags in markdown body",
        },
        {
            "id": "aeo-question-headings",
            "label": "At least 1 question-based H2/H3",
            "passed": len(question_headings) >= 1,
            "detail": f"{len(question_headings)} question headings found",
        },
        {
            "id": "aeo-intro-band",
            "label": "Opening summary in 35–75 word answer band",
            "passed": intro_optimal,
            "detail": f"First paragraph = {intro_words} words",
        },
        {
            "id": "internal-links",
            "label": "At least 2 internal links",
            "passed": len(internal_links) >= 2,
            "detail": f"{len(internal_links)} internal links",
        },
        {
            "id": "image-alt-text",
            "label": "All Markdown images have alt text",
            "passed": len(missing_alt_images) == 0,
            "detail": f"{len(missing_alt_images)} images missing alt",
        },
        {
            "id": "watermark-clean",
            "label": "Zero invisible Unicode watermarks",
            "passed": wm_count == 0,
            "detail": f"{wm_count} watermarks detected",
        },
        {
            "id": "keyword-placement",
            "label": "Target keyword present in title/opening",
            "passed": kw_present,
            "detail": target_keyword or "Not specified",
        },
    ]

    unconfirmed: list[str] = []
    if not author_name or not author_name.strip():
        unconfirmed.append("Author name for BlogPosting schema")
    if not target_url:
        unconfirmed.append("Canonical target URL")

    blog_schema = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": title.strip(),
        "description": (meta_description or "").strip() or "TO CONFIRM: Meta description",
        "author": {
            "@type": "Person",
            "name": (
                author_name.strip()
                if author_name and author_name.strip()
                else "TO CONFIRM: Author Name"
            ),
        },
        "mainEntityOfPage": target_url or "TO CONFIRM: Canonical URL",
    }

    ready_to_publish = all(c["passed"] for c in checks)

    return {
        "eeat_score": eeat_score,
        "aeo_readiness_score": aeo_score,
        "who_how_why": {"who": has_who, "how": has_how, "why": has_why},
        "readability": readability,
        "ready_to_publish": ready_to_publish,
        "pre_publish_checks": checks,
        "blog_posting_jsonld": json.dumps(blog_schema, indent=2),
        "unconfirmed_facts": unconfirmed,
    }
