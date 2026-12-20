"""AEO (Answer Engine Optimization) engine: Direct Answers, PAA, SXO & Entities."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag

from app.services.engines.schema_engine import SchemaAnalysis, analyze_structured_data
from app.services.engines.types import EngineFinding, EngineResult, compute_deduction_score

_WS_RE = re.compile(r"\s+")
_QUESTION_PREFIX_RE = re.compile(
    r"^(who|what|where|when|why|how|can|does|do|is|are|should|which|will)\b",
    re.IGNORECASE,
)
_VS_RE = re.compile(r"\b(vs\.?|versus|compared to|comparison)\b", re.IGNORECASE)
_DEFINITION_RE = re.compile(
    r"\b[A-Z][A-Za-z0-9\s\-]{1,40}\s+(?:is|are|refers to|means)\s+[a-z0-9]",
)

OPTIMAL_ANSWER_MIN = 35
OPTIMAL_ANSWER_MAX = 75
SWEET_SPOT_MIN = 40
SWEET_SPOT_MAX = 60


def _clean(raw: str | None) -> str:
    if not raw:
        return ""
    return _WS_RE.sub(" ", raw).strip()


def is_question_heading(text: str) -> bool:
    """Return True if heading matches PAA/question or comparison framing."""
    cleaned = _clean(text)
    if not cleaned:
        return False
    if cleaned.endswith("?"):
        return True
    if _QUESTION_PREFIX_RE.match(cleaned):
        return True
    return _VS_RE.search(cleaned) is not None


def classify_page_type(
    url: str,
    soup: BeautifulSoup,
    schema: SchemaAnalysis,
) -> str:
    """Classify page into Blog, Product, Service, Comparison, Docs, Category, or Landing."""
    path = urlparse(url).path.lower()
    types = set(schema.schema_types)
    title_text = _clean(soup.title.get_text(" ", strip=True) if soup.title else "").lower()
    h1_el = soup.find("h1")
    h1_text = _clean(h1_el.get_text(" ", strip=True) if h1_el else "").lower()

    if "Product" in types or any(k in path for k in ("/product/", "/shop/", "/p/")):
        return "Product"
    if _VS_RE.search(title_text) or _VS_RE.search(h1_text) or "/vs" in path or "compare" in path:
        return "Comparison"
    if (
        types.intersection({"BlogPosting", "Article", "NewsArticle"})
        or "/blog" in path
        or "/article" in path
        or "/guides" in path
    ):
        return "Blog"
    if any(k in path for k in ("/docs", "/documentation", "/api/", "/reference")) or (
        "TechArticle" in types
    ):
        return "Docs"
    if "CollectionPage" in types or any(k in path for k in ("/category", "/collections", "/tag/")):
        return "Category"
    if "Service" in types or "/services" in path:
        return "Service"
    return "Landing"


def _extract_following_answer_words(heading: Tag) -> tuple[int, str]:
    """Collect prose words directly following `heading` up to the next heading."""
    parts: list[str] = []
    for sib in heading.find_next_siblings():
        if not isinstance(sib, Tag):
            continue
        if sib.name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            break
        if sib.name in ("p", "div", "blockquote"):
            txt = _clean(sib.get_text(" ", strip=True))
            if txt:
                parts.append(txt)
                break
    combined = " ".join(parts)
    return len(combined.split()) if combined else 0, combined[:160]


def analyze_page_aeo(
    html: str,
    url: str,
    *,
    schema: SchemaAnalysis | None = None,
) -> EngineResult:
    """Evaluate AEO readiness: question headings, 40-60w answers, SXO, and entity graph."""
    soup = BeautifulSoup(html, "lxml")
    resolved_schema = schema or analyze_structured_data(html, page_url=url)
    findings: list[EngineFinding] = []

    page_type = classify_page_type(url, soup, resolved_schema)

    # 1. Question-based headings & direct answer blocks
    headings = [h for h in soup.find_all(["h2", "h3"]) if isinstance(h, Tag)]
    question_headings: list[dict[str, Any]] = []
    optimal_answers = 0
    sweet_spot_answers = 0

    for h in headings:
        h_text = _clean(h.get_text(" ", strip=True))
        if not is_question_heading(h_text):
            continue
        word_count, preview = _extract_following_answer_words(h)
        in_optimal = OPTIMAL_ANSWER_MIN <= word_count <= OPTIMAL_ANSWER_MAX
        in_sweet_spot = SWEET_SPOT_MIN <= word_count <= SWEET_SPOT_MAX
        if in_optimal:
            optimal_answers += 1
        if in_sweet_spot:
            sweet_spot_answers += 1
        question_headings.append(
            {
                "heading": h_text[:120],
                "answer_word_count": word_count,
                "in_optimal_band": in_optimal,
                "in_sweet_spot": in_sweet_spot,
                "preview": preview,
            }
        )

    if not question_headings and page_type in ("Blog", "Docs", "Comparison", "Service"):
        findings.append(
            EngineFinding(
                pillar="AEO",
                category="Direct Answers",
                rule_id="aeo-missing-question-headings",
                severity="Medium",
                title="No question-based H2/H3 headings for PAA & Answer Engines",
                evidence=f"0 of {len(headings)} H2/H3 headings use question/comparison framing",
                recommendation=(
                    "Add clear question-framed H2/H3 headings (What/How/Why/vs) followed by "
                    "self-contained 40–60 word answers."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect H2/H3 tags for natural user questions.",
                page_url=url,
            )
        )
    elif question_headings and optimal_answers == 0:
        counts = [q["answer_word_count"] for q in question_headings[:4]]
        findings.append(
            EngineFinding(
                pillar="AEO",
                category="Direct Answers",
                rule_id="aeo-answer-length-off-band",
                severity="Medium",
                title="Question headings lack concise 40–60 word answer blocks",
                evidence=f"Observed answer word counts below question headings: {counts}",
                recommendation=(
                    "Place a crisp 40–60 word summary paragraph directly beneath each "
                    "question H2/H3."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify first paragraph after question H2/H3 is 35–75 words.",
                page_url=url,
            )
        )

    # 2. Definition pattern & Snippet format fit (lists / tables)
    paragraphs = [_clean(p.get_text(" ", strip=True)) for p in soup.find_all("p")]
    early_text = " ".join(paragraphs[:5])
    has_definition = _DEFINITION_RE.search(early_text) is not None

    list_count = len(soup.find_all(["ol", "ul"]))
    table_count = len(soup.find_all("table"))
    has_how_heading = any("how" in q["heading"].lower() for q in question_headings)

    if page_type == "Comparison" and table_count == 0:
        findings.append(
            EngineFinding(
                pillar="AEO",
                category="SXO",
                rule_id="aeo-comparison-missing-table",
                severity="Medium",
                title="Comparison page lacks structured HTML <table>",
                evidence=f"Page classified as Comparison ({url}) with 0 <table> elements",
                recommendation=(
                    "Add a semantic <table> with <thead>/<th> comparing options for AI "
                    "and snippet extraction."
                ),
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Confirm a semantic <table> summarizes key differences.",
                page_url=url,
            )
        )
    if has_how_heading and list_count == 0:
        findings.append(
            EngineFinding(
                pillar="AEO",
                category="Snippet Format",
                rule_id="aeo-procedural-missing-list",
                severity="Low",
                title="Procedural 'How' section lacks <ol>/<ul> list formatting",
                evidence="Detected 'How' question heading with 0 list elements",
                recommendation="Format step-by-step instructions using ordered <ol> lists.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify procedural steps use <ol><li> markup.",
                page_url=url,
            )
        )

    # 3. Speakable / QAPage signal check
    has_speakable = any("speakable" in blk for blk in resolved_schema.jsonld_blocks)
    has_qapage = "QAPage" in resolved_schema.schema_types

    # 4. Entity Disambiguation (@id and sameAs)
    if not resolved_schema.has_at_id or not resolved_schema.has_same_as:
        missing_parts = []
        if not resolved_schema.has_at_id:
            missing_parts.append("@id")
        if not resolved_schema.has_same_as:
            missing_parts.append("sameAs")
        findings.append(
            EngineFinding(
                pillar="AEO",
                category="Entities",
                rule_id="aeo-weak-entity-graph",
                severity="Low",
                title=f"Entity graph missing {', '.join(missing_parts)} disambiguation",
                evidence=(
                    f"has_at_id={resolved_schema.has_at_id}, "
                    f"has_same_as={resolved_schema.has_same_as}"
                ),
                recommendation=(
                    "Link Organization/Person/WebSite nodes with stable @id URIs and authoritative "
                    "sameAs profiles (Wikipedia, GitHub, LinkedIn)."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Check JSON-LD nodes include @id and sameAs arrays.",
                page_url=url,
            )
        )

    # Subscores & weighted AEO score
    direct_findings = [f for f in findings if f.category == "Direct Answers"]
    sxo_findings = [f for f in findings if f.category in ("SXO", "Snippet Format")]
    entity_findings = [f for f in findings if f.category == "Entities"]

    direct_score = compute_deduction_score(direct_findings)
    if question_headings and optimal_answers > 0 and sweet_spot_answers == 0:
        direct_score = max(0.0, round(direct_score - 5.0, 1))
    sxo_score = compute_deduction_score(sxo_findings)
    entity_score = compute_deduction_score(entity_findings)

    overall_aeo = round(
        (direct_score * 0.45) + (sxo_score * 0.30) + (entity_score * 0.25),
        1,
    )

    return EngineResult(
        pillar="AEO",
        score=overall_aeo,
        subscores={
            "direct_answers": direct_score,
            "sxo_format": sxo_score,
            "entity_graph": entity_score,
        },
        metrics={
            "page_type": page_type,
            "question_heading_count": len(question_headings),
            "optimal_answer_count": optimal_answers,
            "sweet_spot_40_60_count": sweet_spot_answers,
            "question_headings": question_headings,
            "has_definition_pattern": has_definition,
            "list_count": list_count,
            "table_count": table_count,
            "has_speakable": has_speakable,
            "has_qapage": has_qapage,
            "has_at_id": resolved_schema.has_at_id,
            "has_same_as": resolved_schema.has_same_as,
        },
        findings=findings,
    )
