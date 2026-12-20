"""Keyword clustering, cannibalization detection, and Blog Content Brief generator."""

from __future__ import annotations

import json
import re
from typing import Any

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 2}


def build_keyword_cluster(
    *,
    seed_keyword: str,
    gsc_queries: list[dict[str, Any]] | None = None,
    existing_pages: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build hub-and-spoke cluster map with strict null precision for unmeasured volumes."""
    seed_clean = seed_keyword.strip()
    seed_toks = _tokens(seed_clean)

    spokes: list[dict[str, Any]] = []
    seen_kw: set[str] = {seed_clean.lower()}

    # 1. Ground spokes in real GSC queries when connected
    for q in gsc_queries or []:
        q_text = str(q.get("query_text") or q.get("query") or "").strip()
        if not q_text or q_text.lower() in seen_kw:
            continue
        if seed_toks.intersection(_tokens(q_text)):
            seen_kw.add(q_text.lower())
            intent = (
                "comparison"
                if "vs" in q_text.lower() or "compare" in q_text.lower()
                else "how_to"
                if q_text.lower().startswith("how")
                else "informational"
            )
            spokes.append(
                {
                    "keyword": q_text,
                    "intent": intent,
                    "gsc_impressions": q.get("impressions"),
                    "gsc_position": q.get("position"),
                    "search_volume": None,  # Strict null precision (never fabricated)
                    "keyword_difficulty": None,
                }
            )
        if len(spokes) >= 10:
            break

    # 2. Deterministic structural spoke suggestions (zero fabricated volume/KD)
    templates = [
        (f"What is {seed_clean}?", "definition"),
        (f"How to implement {seed_clean}", "how_to"),
        (f"{seed_clean} checklist & best practices", "checklist"),
        (f"{seed_clean} vs alternatives", "comparison"),
    ]
    for kw, intent in templates:
        if kw.lower() not in seen_kw:
            seen_kw.add(kw.lower())
            spokes.append(
                {
                    "keyword": kw,
                    "intent": intent,
                    "gsc_impressions": None,
                    "gsc_position": None,
                    "search_volume": None,
                    "keyword_difficulty": None,
                }
            )

    # 3. Cannibalization detection across existing crawled pages
    cannibalization: list[dict[str, Any]] = []
    matching_urls: list[str] = []
    for p in existing_pages or []:
        title = str(p.get("title") or "")
        url = str(p.get("url") or "")
        if seed_toks and len(seed_toks.intersection(_tokens(title + " " + url))) >= max(
            1, len(seed_toks) // 2
        ):
            matching_urls.append(url)
    if len(matching_urls) > 1:
        cannibalization.append(
            {
                "keyword": seed_clean,
                "competing_urls": matching_urls[:6],
                "recommendation": (
                    "Consolidate overlapping pages or differentiate intents via canonical/"
                    "internal links."
                ),
            }
        )

    return {
        "seed_keyword": seed_clean,
        "pillar_title": f"The Complete Guide to {seed_clean}",
        "spokes": spokes,
        "cannibalization_warnings": cannibalization,
    }


def generate_content_brief(
    *,
    target_keyword: str,
    title: str | None = None,
    internal_link_targets: list[str] | None = None,
    author_name: str | None = None,
) -> dict[str, Any]:
    """Produce structured AEO/SEO content brief and BlogPosting JSON-LD."""
    kw = target_keyword.strip()
    resolved_title = (title or f"What Is {kw.title()}? Complete Practical Guide").strip()
    outline = [
        {
            "level": "H1",
            "heading": resolved_title,
            "guidance": "Follow with 40–60 word direct answer.",
        },
        {
            "level": "H2",
            "heading": f"What is {kw}?",
            "guidance": "Concise definition + primary entity context.",
        },
        {
            "level": "H2",
            "heading": f"How does {kw} work step by step?",
            "guidance": "Include numbered <ol> steps.",
        },
        {
            "level": "H2",
            "heading": f"{kw.title()} comparison & key tradeoffs",
            "guidance": "Include semantic comparison <table>.",
        },
        {
            "level": "H2",
            "heading": f"Common mistakes with {kw}",
            "guidance": "Cite observable evidence and verification checks.",
        },
    ]
    paa_questions = [
        f"What is {kw} and why does it matter?",
        f"How long does {kw} take to implement?",
        f"How do you verify {kw} results?",
    ]
    schema_obj = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": resolved_title,
        "author": {
            "@type": "Person",
            "name": (
                author_name.strip()
                if author_name and author_name.strip()
                else "TO CONFIRM: Author Name"
            ),
        },
    }
    return {
        "target_keyword": kw,
        "suggested_title": resolved_title,
        "target_word_count_band": "1200-1800",
        "outline": outline,
        "paa_questions": paa_questions,
        "internal_link_targets": (internal_link_targets or [])[:8],
        "recommended_jsonld": json.dumps(schema_obj, indent=2),
    }
