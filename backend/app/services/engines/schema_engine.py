"""Structured data (JSON-LD, Microdata, RDFa) extractor, validator & generator."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup

from app.services.engines.types import EngineFinding, compute_deduction_score

# Google Search structured-data deprecations (2024 - May 2026)
DEPRECATED_SCHEMA_TYPES: dict[str, str] = {
    "HowTo": "HowTo rich results were deprecated by Google across desktop and mobile.",
    "SpecialAnnouncement": "SpecialAnnouncement structured data was deprecated by Google.",
    "CourseInfo": "CourseInfo rich result was retired by Google.",
    "ClaimReview": "ClaimReview rich result was deprecated by Google.",
    "VehicleListing": "VehicleListing structured data is deprecated/restricted.",
    "PracticeProblem": "PracticeProblem rich result was retired by Google.",
}

# Retired from Google SERP rich results on May 7, 2026 — Info only, never recommend for SERP.
INFO_ONLY_SCHEMA_TYPES: dict[str, str] = {
    "FAQPage": (
        "FAQPage rich results were retired by Google on May 7, 2026; retain only for "
        "AEO/LLM comprehension and do not expect SERP rich results."
    ),
}

# Required or strongly expected Schema.org fields per core entity type
SCHEMA_REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "Organization": ("name", "url"),
    "LocalBusiness": ("name", "address"),
    "WebSite": ("name", "url"),
    "Article": ("headline", "author", "datePublished"),
    "BlogPosting": ("headline", "author", "datePublished"),
    "NewsArticle": ("headline", "author", "datePublished"),
    "Product": ("name", "offers"),
    "BreadcrumbList": ("itemListElement",),
    "Person": ("name",),
    "SoftwareApplication": ("name", "operatingSystem"),
    "Event": ("name", "startDate", "location"),
}

_LD_JSON_RE = re.compile(r"application/ld\+json", re.IGNORECASE)


@dataclass
class SchemaAnalysis:
    """Extracted structured data inventory and validation findings."""

    jsonld_blocks: list[dict[str, Any]] = field(default_factory=list)
    schema_types: list[str] = field(default_factory=list)
    parse_errors: list[str] = field(default_factory=list)
    microdata_types: list[str] = field(default_factory=list)
    rdfa_present: bool = False
    has_organization: bool = False
    has_website: bool = False
    has_person: bool = False
    has_same_as: bool = False
    has_at_id: bool = False
    findings: list[EngineFinding] = field(default_factory=list)
    score: float = 100.0


def _flatten_jsonld_items(parsed: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    stack: list[Any] = [parsed]
    while stack:
        current = stack.pop(0)
        if isinstance(current, list):
            stack = list(current) + stack
        elif isinstance(current, dict):
            graph = current.get("@graph")
            if isinstance(graph, list):
                for node in graph:
                    if isinstance(node, dict):
                        node_copy = dict(node)
                        if "@context" not in node_copy and "@context" in current:
                            node_copy["@context"] = current["@context"]
                        items.append(node_copy)
            else:
                items.append(current)
    return items


def _normalize_types(raw_type: Any) -> list[str]:
    if isinstance(raw_type, str) and raw_type.strip():
        return [raw_type.strip()]
    if isinstance(raw_type, list):
        return [str(t).strip() for t in raw_type if isinstance(t, str) and t.strip()]
    return []


def analyze_structured_data(
    html: str,
    *,
    page_url: str | None = None,
    is_homepage: bool = False,
) -> SchemaAnalysis:
    """Extract and validate JSON-LD, Microdata, and RDFa from HTML (pure function)."""
    soup = BeautifulSoup(html, "lxml")
    analysis = SchemaAnalysis()
    seen_types: set[str] = set()

    ld_scripts = soup.find_all("script", attrs={"type": _LD_JSON_RE})
    for idx, script in enumerate(ld_scripts, start=1):
        raw_json = (script.string or script.get_text() or "").strip()
        if not raw_json:
            analysis.parse_errors.append(f"Empty JSON-LD script block #{idx}")
            analysis.findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="Schema",
                    rule_id="schema-empty-jsonld",
                    severity="Medium",
                    title="Empty JSON-LD script block detected",
                    evidence=f"<script type='application/ld+json'> block #{idx} is empty",
                    recommendation="Populate valid JSON-LD or remove the empty script tag.",
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check="Inspect DOM for non-empty application/ld+json blocks.",
                    page_url=page_url,
                )
            )
            continue

        try:
            parsed = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            err_msg = f"Block #{idx}: {exc.msg} (line {exc.lineno}, col {exc.colno})"
            analysis.parse_errors.append(err_msg)
            analysis.findings.append(
                EngineFinding(
                    pillar="SEO",
                    category="Schema",
                    rule_id="schema-invalid-json",
                    severity="High",
                    title="Malformed JSON-LD syntax",
                    evidence=err_msg,
                    recommendation="Fix JSON syntax errors (trailing commas, unescaped quotes).",
                    effort="Low",
                    surface="Codebase/CMS",
                    verify_check="Parse all <script type='application/ld+json'> with json.loads().",
                    page_url=page_url,
                )
            )
            continue

        for node in _flatten_jsonld_items(parsed):
            analysis.jsonld_blocks.append(node)
            context = node.get("@context")
            if isinstance(context, str) and "schema.org" not in context.lower():
                analysis.findings.append(
                    EngineFinding(
                        pillar="SEO",
                        category="Schema",
                        rule_id="schema-non-schemaorg-context",
                        severity="Low",
                        title="JSON-LD @context does not reference schema.org",
                        evidence=f"@context={context!r}",
                        recommendation=(
                            "Set '@context': 'https://schema.org' on root JSON-LD nodes."
                        ),
                        effort="Low",
                        surface="Codebase/CMS",
                        verify_check="Check @context contains https://schema.org.",
                        page_url=page_url,
                    )
                )

            if node.get("@id"):
                analysis.has_at_id = True
            if node.get("sameAs"):
                analysis.has_same_as = True

            node_types = _normalize_types(node.get("@type"))
            if not node_types:
                analysis.findings.append(
                    EngineFinding(
                        pillar="SEO",
                        category="Schema",
                        rule_id="schema-missing-type",
                        severity="Medium",
                        title="JSON-LD node missing @type",
                        evidence=f"Node keys: {sorted(node.keys())[:8]}",
                        recommendation="Add an explicit Schema.org @type to every JSON-LD entity.",
                        effort="Low",
                        surface="Codebase/CMS",
                        verify_check="Ensure every JSON-LD node includes a valid @type.",
                        page_url=page_url,
                    )
                )
                continue

            for stype in node_types:
                if stype not in seen_types:
                    seen_types.add(stype)
                    analysis.schema_types.append(stype)

                if stype in ("Organization", "LocalBusiness"):
                    analysis.has_organization = True
                if stype == "WebSite":
                    analysis.has_website = True
                if stype == "Person":
                    analysis.has_person = True

                # Check 2024-2026 deprecations
                if stype in DEPRECATED_SCHEMA_TYPES:
                    analysis.findings.append(
                        EngineFinding(
                            pillar="SEO",
                            category="Schema",
                            rule_id=f"schema-deprecated-{stype.lower()}",
                            severity="Medium",
                            title=f"Deprecated structured data type: {stype}",
                            evidence=f"@type='{stype}' found in JSON-LD",
                            recommendation=(
                                f"{DEPRECATED_SCHEMA_TYPES[stype]} Remove or replace with "
                                "supported Schema.org types."
                            ),
                            effort="Low",
                            surface="Codebase/CMS",
                            verify_check=f"Confirm '{stype}' is no longer emitted in JSON-LD.",
                            page_url=page_url,
                        )
                    )
                elif stype in INFO_ONLY_SCHEMA_TYPES:
                    analysis.findings.append(
                        EngineFinding(
                            pillar="SEO",
                            category="Schema",
                            rule_id=f"schema-retired-rich-result-{stype.lower()}",
                            severity="Info",
                            title=f"{stype} rich results retired (May 7, 2026)",
                            evidence=f"@type='{stype}' present in JSON-LD",
                            recommendation=INFO_ONLY_SCHEMA_TYPES[stype],
                            effort="Low",
                            surface="Codebase/CMS",
                            verify_check=(
                                "Verify FAQPage is kept only for AI/AEO parity if desired."
                            ),
                            page_url=page_url,
                        )
                    )

                # Required property check
                req_fields = SCHEMA_REQUIRED_FIELDS.get(stype, ())
                missing_fields = [f for f in req_fields if not node.get(f)]
                if missing_fields:
                    analysis.findings.append(
                        EngineFinding(
                            pillar="SEO",
                            category="Schema",
                            rule_id="schema-missing-required-fields",
                            severity="Medium",
                            title=f"{stype} schema missing required fields",
                            evidence=f"Missing: {', '.join(missing_fields)}",
                            recommendation=(
                                f"Add {', '.join(missing_fields)} to the {stype} JSON-LD object."
                            ),
                            effort="Low",
                            surface="Codebase/CMS",
                            verify_check=f"Validate {stype} includes {', '.join(missing_fields)}.",
                            page_url=page_url,
                        )
                    )

                # Self-serving review check on Organization/LocalBusiness
                if stype in ("Organization", "LocalBusiness") and (
                    "aggregateRating" in node or "review" in node
                ):
                    analysis.findings.append(
                        EngineFinding(
                            pillar="SEO",
                            category="Schema",
                            rule_id="schema-self-serving-review",
                            severity="Medium",
                            title=f"Self-serving review markup on {stype}",
                            evidence=f"{stype} includes aggregateRating/review directly on site",
                            recommendation=(
                                "Google does not show review stars for self-serving Organization/"
                                "LocalBusiness reviews; move reviews to Product or third-party."
                            ),
                            effort="Low",
                            surface="Codebase/CMS",
                            verify_check="Remove self-serving aggregateRating from Organization.",
                            page_url=page_url,
                        )
                    )

    # Detect Microdata & RDFa presence
    micro_seen: set[str] = set()
    for tag in soup.find_all(attrs={"itemtype": True}):
        val = str(tag.get("itemtype", "")).strip()
        if val and val not in micro_seen:
            micro_seen.add(val)
            analysis.microdata_types.append(val)
    analysis.rdfa_present = soup.find(attrs={"typeof": True}) is not None

    if not analysis.jsonld_blocks and not analysis.parse_errors and not analysis.microdata_types:
        analysis.findings.append(
            EngineFinding(
                pillar="SEO",
                category="Schema",
                rule_id="schema-none-detected",
                severity="High" if is_homepage else "Medium",
                title="No structured data (JSON-LD) detected",
                evidence="0 application/ld+json blocks and 0 Microdata items found",
                recommendation=(
                    "Add JSON-LD structured data (e.g., Organization + WebSite on homepage, "
                    "Article/BlogPosting or Product on detail pages)."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Confirm valid <script type='application/ld+json'> renders in HTML.",
                page_url=page_url,
            )
        )
    elif is_homepage and (not analysis.has_organization or not analysis.has_website):
        missing = []
        if not analysis.has_organization:
            missing.append("Organization/LocalBusiness")
        if not analysis.has_website:
            missing.append("WebSite")
        analysis.findings.append(
            EngineFinding(
                pillar="SEO",
                category="Schema",
                rule_id="schema-homepage-core-entities",
                severity="Medium",
                title=f"Homepage missing {', '.join(missing)} JSON-LD",
                evidence=f"Found schema types: {analysis.schema_types or ['none']}",
                recommendation=(
                    f"Include {' and '.join(missing)} with @id and sameAs links on the homepage."
                ),
                effort="Low",
                surface="Codebase/CMS",
                verify_check="Inspect homepage JSON-LD @graph for Organization and WebSite.",
                page_url=page_url,
            )
        )

    analysis.score = compute_deduction_score(analysis.findings)
    return analysis


def generate_organization_jsonld(
    *,
    name: str | None,
    url: str,
    logo_url: str | None = None,
    same_as: list[str] | None = None,
) -> tuple[str, list[str]]:
    """Build verified Organization JSON-LD with TO CONFIRM markers for missing facts."""
    unconfirmed: list[str] = []
    org_name = name.strip() if name and name.strip() else "TO CONFIRM: Organization Name"
    if org_name.startswith("TO CONFIRM:"):
        unconfirmed.append("Organization legal/brand name")

    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": f"{url.rstrip('/')}/#organization",
        "name": org_name,
        "url": url,
    }
    if logo_url:
        payload["logo"] = logo_url
    else:
        unconfirmed.append("Organization logo URL")

    if same_as:
        payload["sameAs"] = same_as
    else:
        unconfirmed.append("Authoritative sameAs profile URLs (LinkedIn, GitHub, Wikipedia)")

    return json.dumps(payload, indent=2), unconfirmed


def generate_website_jsonld(*, name: str | None, url: str) -> tuple[str, list[str]]:
    """Build verified WebSite JSON-LD linked via @id to Organization."""
    unconfirmed: list[str] = []
    site_name = name.strip() if name and name.strip() else "TO CONFIRM: Site Name"
    if site_name.startswith("TO CONFIRM:"):
        unconfirmed.append("WebSite display name")

    root = url.rstrip("/")
    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "@id": f"{root}/#website",
        "name": site_name,
        "url": url,
        "publisher": {"@id": f"{root}/#organization"},
    }
    return json.dumps(payload, indent=2), unconfirmed
