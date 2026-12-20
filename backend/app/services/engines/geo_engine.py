"""GEO (Generative Engine Optimization) engine: 17 AI bots, Citability & llms.txt."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup, Tag

from app.services.crawler.fetcher import safe_fetch
from app.services.crawler.robots import RobotsPolicy
from app.services.engines.schema_engine import SchemaAnalysis, analyze_structured_data
from app.services.engines.types import EngineFinding, EngineResult, compute_deduction_score

_WS_RE = re.compile(r"\s+")
_STAT_RE = re.compile(r"\b\d+(?:\.\d+)?%|\$\d+|\b20[12]\d\b")
_CONTENT_SIGNAL_RE = re.compile(r"content-signal\s*:\s*([^\n\r]+)", re.IGNORECASE)


@dataclass(frozen=True)
class AiCrawlerSpec:
    """Metadata for one AI crawler tracked by EchoSEO."""

    token: str
    group: str  # "search_citability" | "model_training" | "user_triggered"
    operator: str
    purpose: str


AI_CRAWLERS: tuple[AiCrawlerSpec, ...] = (
    # Search Citability (5)
    AiCrawlerSpec("OAI-SearchBot", "search_citability", "OpenAI", "ChatGPT Search citability"),
    AiCrawlerSpec("Claude-SearchBot", "search_citability", "Anthropic", "Claude Search citability"),
    AiCrawlerSpec("PerplexityBot", "search_citability", "Perplexity", "Perplexity Search index"),
    AiCrawlerSpec("Googlebot", "search_citability", "Google", "Google Search & AI Overviews"),
    AiCrawlerSpec("Applebot", "search_citability", "Apple", "Apple Intelligence & Spotlight"),
    # Model Training (7)
    AiCrawlerSpec("GPTBot", "model_training", "OpenAI", "Foundation model training"),
    AiCrawlerSpec("ClaudeBot", "model_training", "Anthropic", "Foundation model training"),
    AiCrawlerSpec("Google-Extended", "model_training", "Google", "Gemini training & grounding"),
    AiCrawlerSpec("Applebot-Extended", "model_training", "Apple", "Apple model training"),
    AiCrawlerSpec("CCBot", "model_training", "Common Crawl", "Open web training corpus"),
    AiCrawlerSpec("Bytespider", "model_training", "ByteDance", "LLM training corpus"),
    AiCrawlerSpec("meta-externalagent", "model_training", "Meta", "Meta AI training"),
    # User-Triggered Fetchers (5)
    AiCrawlerSpec("ChatGPT-User", "user_triggered", "OpenAI", "Live user-prompted browsing"),
    AiCrawlerSpec("Claude-User", "user_triggered", "Anthropic", "Live user-prompted browsing"),
    AiCrawlerSpec("Perplexity-User", "user_triggered", "Perplexity", "Live user-prompted browsing"),
    AiCrawlerSpec("Google-Agent", "user_triggered", "Google", "User-triggered Gemini/Agent fetch"),
    AiCrawlerSpec("Google-GeminiNotebook", "user_triggered", "Google", "NotebookLM user fetch"),
)


def _clean(raw: str | None) -> str:
    return _WS_RE.sub(" ", raw or "").strip()


def evaluate_ai_crawler_matrix(
    robots: RobotsPolicy,
) -> tuple[dict[str, dict[str, Any]], list[EngineFinding]]:
    """Evaluate all 17 AI crawlers strictly grouped into search, training, and user-triggered."""
    matrix: dict[str, dict[str, Any]] = {
        "search_citability": {},
        "model_training": {},
        "user_triggered": {},
    }
    findings: list[EngineFinding] = []
    blocked_search: list[str] = []
    blocked_training: list[str] = []
    blocked_user: list[str] = []

    for spec in AI_CRAWLERS:
        allowed = robots.is_allowed(spec.token, "/")
        matrix[spec.group][spec.token] = {
            "allowed": allowed,
            "operator": spec.operator,
            "purpose": spec.purpose,
        }
        if allowed is False:
            if spec.group == "search_citability":
                blocked_search.append(spec.token)
            elif spec.group == "model_training":
                blocked_training.append(spec.token)
            else:
                blocked_user.append(spec.token)

    if blocked_search:
        has_googlebot = "Googlebot" in blocked_search
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="AI Crawlers",
                rule_id="geo-search-citability-bots-blocked",
                severity="Critical" if has_googlebot else "High",
                title="AI search citability bots blocked in robots.txt",
                evidence=f"Blocked search_citability bots: {', '.join(blocked_search)}",
                recommendation=(
                    "Allow search citability crawlers (OAI-SearchBot, Claude-SearchBot, "
                    "PerplexityBot, Googlebot, Applebot) if you want citations in AI answers; "
                    "you can still disallow model_training bots separately."
                ),
                effort="Low",
                surface="Hosting/DNS",
                verify_check="Test robots.txt rules per search_citability user-agent.",
            )
        )
    if blocked_user:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="AI Crawlers",
                rule_id="geo-user-fetchers-blocked",
                severity="Medium",
                title="User-triggered AI fetchers blocked in robots.txt",
                evidence=f"Blocked user_triggered bots: {', '.join(blocked_user)}",
                recommendation=(
                    "Allow user-triggered fetchers (ChatGPT-User, Claude-User, Perplexity-User, "
                    "Google-Agent) so live user links resolve cleanly."
                ),
                effort="Low",
                surface="Hosting/DNS",
                verify_check="Verify robots.txt allows user_triggered fetchers.",
            )
        )
    if blocked_training:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="AI Crawlers",
                rule_id="geo-model-training-bots-blocked",
                severity="Info",
                title="Model training crawlers explicitly disallowed (governance policy)",
                evidence=f"Blocked model_training bots: {', '.join(blocked_training)}",
                recommendation=(
                    "No SEO/citability penalty: blocking GPTBot/ClaudeBot/Google-Extended "
                    "only opts out of model training while search_citability remains independent."
                ),
                effort="Low",
                surface="Hosting/DNS",
                verify_check="Confirm training opt-out matches your organization's AI policy.",
            )
        )

    return matrix, findings


def parse_content_signals(
    robots_text: str,
    headers: dict[str, str] | None = None,
) -> dict[str, str]:
    """Extract `Content-Signal` directives from HTTP headers or robots.txt."""
    signals: dict[str, str] = {}
    lower_headers = {k.lower(): v for k, v in (headers or {}).items()}
    raw_sources: list[str] = []
    if "content-signal" in lower_headers:
        raw_sources.append(lower_headers["content-signal"])
    for match in _CONTENT_SIGNAL_RE.finditer(robots_text or ""):
        raw_sources.append(match.group(1))

    for src in raw_sources:
        for item in src.split(","):
            part = item.strip()
            if "=" in part:
                k, v = part.split("=", 1)
                signals[k.strip().lower()] = v.strip().lower()
    return signals


def parse_llms_txt(raw_text: str) -> dict[str, Any]:
    """Parse `/llms.txt` structure (strictly informational, 0 ranking weight)."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    title = ""
    link_count = 0
    section_count = 0
    for ln in lines:
        if ln.startswith("# ") and not title:
            title = ln[2:].strip()
        elif ln.startswith("## "):
            section_count += 1
        elif ln.startswith("- [") and "](" in ln:
            link_count += 1
    return {
        "present": True,
        "title": title or None,
        "section_count": section_count,
        "link_count": link_count,
        "byte_length": len(raw_text.encode("utf-8")),
    }


async def probe_geo_discovery_endpoints(
    origin_url: str,
    *,
    allow_local: bool = False,
    local_targets: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Probe `/llms.txt` and Markdown content negotiation (`Accept: text/markdown`)."""
    parsed = urlparse(origin_url)
    llms_url = urlunparse((parsed.scheme, parsed.netloc, "/llms.txt", "", "", ""))
    llms_res = await safe_fetch(
        llms_url,
        max_bytes=512 * 1024,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )
    llms_info: dict[str, Any] = {"present": False, "status_code": llms_res.status_code}
    if not llms_res.error and llms_res.status_code == 200 and llms_res.text.strip():
        llms_info = parse_llms_txt(llms_res.text)
        llms_info["status_code"] = 200

    # Check Markdown negotiation on homepage
    md_res = await safe_fetch(
        origin_url,
        extra_headers={"Accept": "text/markdown, text/html;q=0.8"},
        max_bytes=256 * 1024,
        allow_local=allow_local,
        local_targets=local_targets,
        transport=transport,
    )
    ct = md_res.headers.get("content-type", "").lower()
    vary = md_res.headers.get("vary", "").lower()
    supports_markdown = "text/markdown" in ct or ("accept" in vary and "text/markdown" in ct)

    return {
        "llms_txt": llms_info,
        "markdown_negotiation": {
            "supported": supports_markdown,
            "content_type": ct or None,
            "vary": vary or None,
        },
    }


def compute_citability_score(
    html: str,
    *,
    schema: SchemaAnalysis | None = None,
    has_js_gap: bool = False,
) -> tuple[float, dict[str, Any], list[EngineFinding]]:
    """Compute heuristic Citability & Provenance score (0-100) from page HTML & schema."""
    soup = BeautifulSoup(html, "lxml")
    resolved_schema = schema or analyze_structured_data(html)
    findings: list[EngineFinding] = []

    body = soup.body or soup
    clone = BeautifulSoup(str(body), "lxml")
    for hidden in clone.find_all(["script", "style", "noscript", "template"]):
        hidden.decompose()
    full_text = _clean(clone.get_text(" ", strip=True))
    words = full_text.split()
    total_words = len(words)

    # 1. Top-30% answer/prose density
    top_slice = " ".join(words[: max(1, int(total_words * 0.30))])
    top_sentences = [s for s in re.split(r"[.!?]+", top_slice) if len(s.split()) >= 8]
    has_top_density = total_words >= 120 and len(top_sentences) >= 2

    # 2. Factual / citation density (numbers, %, years, outbound citations, blockquote/cite)
    stat_matches = _STAT_RE.findall(full_text)
    cite_tags = len(soup.find_all(["cite", "blockquote"]))
    ext_citations = sum(
        1
        for a in soup.find_all("a", href=True)
        if isinstance(a, Tag) and str(a.get("href", "")).startswith(("http://", "https://"))
    )
    has_citations = len(stat_matches) >= 2 or cite_tags >= 1 or ext_citations >= 2

    # 3. Author provenance
    has_author_meta = soup.find("meta", attrs={"name": re.compile(r"^author$", re.I)}) is not None
    has_author_rel = soup.find(attrs={"rel": "author"}) is not None
    has_author_schema = any("author" in b for b in resolved_schema.jsonld_blocks)
    has_author = has_author_meta or has_author_rel or has_author_schema

    # 4. Date recency / timestamps
    has_time_tag = soup.find("time", attrs={"datetime": True}) is not None
    has_date_meta = (
        soup.find(
            "meta",
            attrs={"property": re.compile(r"article:(published|modified)_time", re.I)},
        )
        is not None
    )
    has_date_schema = any(
        "datePublished" in b or "dateModified" in b for b in resolved_schema.jsonld_blocks
    )
    has_dates = has_time_tag or has_date_meta or has_date_schema

    if not has_top_density:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="Citability",
                rule_id="geo-weak-top30-answer-density",
                severity="Medium",
                title="Low direct answer density in top 30% of page",
                evidence=(
                    f"Total visible words={total_words}; "
                    f"top-30% substantive sentences={len(top_sentences)}"
                ),
                recommendation=(
                    "Place a concise summary and key takeaway statements within the top 30% "
                    "of the document before long boilerplate."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify opening 30% contains >= 2 substantive factual sentences.",
            )
        )
    if not has_citations:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="Citability",
                rule_id="geo-low-citation-density",
                severity="Low",
                title="Low verifiable data & citation density",
                evidence=(
                    f"stats={len(stat_matches)}, cite/blockquote={cite_tags}, "
                    f"external_links={ext_citations}"
                ),
                recommendation=(
                    "Include concrete metrics, dates, primary-source links, or blockquotes "
                    "to raise AI citation confidence."
                ),
                effort="Medium",
                surface="Codebase/CMS",
                verify_check="Confirm claims are backed by numbers or outbound source citations.",
            )
        )
    if not has_author:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="Citability",
                rule_id="geo-missing-author-provenance",
                severity="Low",
                title="Missing machine-readable author provenance",
                evidence="No meta[name=author], rel=author, or JSON-LD author detected",
                recommendation=(
                    "Add visible author attribution plus Person JSON-LD author markup."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Verify author is present in DOM and JSON-LD.",
            )
        )
    if not has_dates:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="Citability",
                rule_id="geo-missing-date-provenance",
                severity="Low",
                title="Missing publication/update date signals",
                evidence="No <time datetime>, article:modified_time, or datePublished found",
                recommendation="Emit <time datetime> and JSON-LD datePublished/dateModified.",
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect DOM for <time datetime> and JSON-LD dateModified.",
            )
        )
    if has_js_gap:
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="Citability",
                rule_id="geo-ssr-citability-risk",
                severity="High",
                title="Core prose relies on client-side JS (AI fetcher blind spot)",
                evidence="Significant raw-HTML vs rendered-DOM delta detected",
                recommendation=(
                    "Server-render primary prose so AI fetchers without JS execution see full text."
                ),
                effort="High",
                surface="Codebase/CMS",
                verify_check=(
                    "Fetch page with curl and verify primary prose is present in raw HTML."
                ),
            )
        )

    score = compute_deduction_score(findings)
    details = {
        "citability_score": score,
        "total_words": total_words,
        "has_top_density": has_top_density,
        "stat_count": len(stat_matches),
        "external_citations": ext_citations,
        "has_author": has_author,
        "has_dates": has_dates,
        "ssr_ready": not has_js_gap,
    }
    return score, details, findings


def analyze_page_geo(
    html: str,
    url: str,
    *,
    robots: RobotsPolicy | None = None,
    headers: dict[str, str] | None = None,
    schema: SchemaAnalysis | None = None,
    has_js_gap: bool = False,
    discovery_probe: dict[str, Any] | None = None,
) -> EngineResult:
    """Run full GEO evaluation (17 AI bots, Citability, Content-Signal, llms.txt Info)."""
    findings: list[EngineFinding] = []
    crawler_matrix: dict[str, dict[str, Any]] = {}
    crawler_score: float | None = None

    if robots is not None:
        crawler_matrix, bot_findings = evaluate_ai_crawler_matrix(robots)
        findings.extend(bot_findings)
        crawler_score = compute_deduction_score(bot_findings)

    citability_score, citability_details, cit_findings = compute_citability_score(
        html, schema=schema, has_js_gap=has_js_gap
    )
    for f in cit_findings:
        f.page_url = url
    findings.extend(cit_findings)

    robots_text = robots.raw_text if robots else ""
    content_signals = parse_content_signals(robots_text, headers)

    llms_info = (discovery_probe or {}).get("llms_txt", {"present": False})
    if not llms_info.get("present"):
        findings.append(
            EngineFinding(
                pillar="GEO",
                category="Discovery",
                rule_id="geo-llms-txt-absent",
                severity="Info",
                title="/llms.txt not detected (informational only, 0 ranking weight)",
                evidence=f"Checked /llms.txt for {url}",
                recommendation=(
                    "Optional: publish a concise /llms.txt directory for LLM developer agents. "
                    "Note: /llms.txt does NOT boost Google Search rankings."
                ),
                effort="Low",
                surface="Hosting/DNS",
                verify_check="Optional: verify /llms.txt returns 200 text/plain if published.",
                page_url=url,
            )
        )

    if crawler_score is not None:
        overall_geo = round((citability_score * 0.60) + (crawler_score * 0.40), 1)
    else:
        overall_geo = citability_score

    return EngineResult(
        pillar="GEO",
        score=overall_geo,
        subscores={
            "citability": citability_score,
            "ai_crawlers": crawler_score,
        },
        metrics={
            **citability_details,
            "ai_crawler_matrix": crawler_matrix,
            "content_signals": content_signals,
            "llms_txt": llms_info,
            "markdown_negotiation": (discovery_probe or {}).get("markdown_negotiation", {}),
        },
        findings=findings,
    )
