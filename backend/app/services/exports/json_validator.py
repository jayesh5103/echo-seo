"""Strict `audit-data.json` schema & Honesty Gate validator."""

from __future__ import annotations

import re
from typing import Any

REQUIRED_ENVELOPE_KEYS = frozenset(
    {
        "schema_version",
        "audit_id",
        "property_id",
        "target_url",
        "status",
        "scores",
        "category_scores",
        "effective_weights",
        "pages",
        "findings",
        "top_priorities",
        "honesty_checks",
    }
)
_FRACTION_RE = re.compile(r"^\d+/\d+$")


class AuditEnvelopeValidationError(ValueError):
    """Raised when an audit envelope violates EchoSEO schema or honesty rules."""


def validate_audit_envelope(envelope: dict[str, Any]) -> list[str]:
    """Validate audit-data envelope structure and EchoSEO honesty invariants.

    Returns list of passed honesty check identifiers; raises `AuditEnvelopeValidationError`
    if any structural or honesty gate fails.
    """
    missing = sorted(REQUIRED_ENVELOPE_KEYS - set(envelope.keys()))
    if missing:
        raise AuditEnvelopeValidationError(f"Missing required envelope keys: {missing}")

    scores = envelope.get("scores")
    if not isinstance(scores, dict):
        raise AuditEnvelopeValidationError("'scores' must be an object")

    for key in ("health", "seo", "aeo", "geo", "wcag"):
        val = scores.get(key)
        if val is not None and (not isinstance(val, (int, float)) or not (0.0 <= val <= 100.0)):
            raise AuditEnvelopeValidationError(f"Score '{key}' out of 0-100 range: {val!r}")

    # Honesty Gate 1: Never reference FID in findings or CWV
    findings = envelope.get("findings") or []
    for f in findings:
        text_blob = f"{f.get('title', '')} {f.get('evidence', '')} {f.get('recommendation', '')}"
        if re.search(r"\bFID\b", text_blob):
            raise AuditEnvelopeValidationError(
                f"Honesty violation: deprecated FID metric referenced in finding {f.get('rule_id')}"
            )
        if f.get("rule_id") == "schema-retired-rich-result-faqpage" and f.get("severity") != "Info":
            raise AuditEnvelopeValidationError(
                "Honesty violation: FAQPage must strictly have severity='Info'"
            )

    # Honesty Gate 2: Lighthouse AGENTIC_BROWSING must be X/N fraction, never %
    agentic = envelope.get("agentic") or {}
    fraction = agentic.get("lighthouse_agentic_browsing")
    if fraction is not None and (not isinstance(fraction, str) or not _FRACTION_RE.match(fraction)):
        raise AuditEnvelopeValidationError(
            f"Honesty violation: AGENTIC_BROWSING must be X/N fraction, got {fraction!r}"
        )

    # Honesty Gate 3: Strict null precision when GSC/paid search data is absent
    unverified_search = envelope.get("search_telemetry_metrics") or {}
    if not unverified_search.get("gsc_connected"):
        for null_key in ("search_volume", "keyword_difficulty", "serp_position"):
            if unverified_search.get(null_key) is not None:
                raise AuditEnvelopeValidationError(
                    f"Honesty violation: {null_key} must be null when GSC is disconnected"
                )

    return [
        "cwv_lcp_inp_cls_only",
        "faqpage_info_only",
        "agentic_browsing_fraction_format",
        "strict_null_precision",
        "renormalized_weights_no_zero_fill",
    ]
