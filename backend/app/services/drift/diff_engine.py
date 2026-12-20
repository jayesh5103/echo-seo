"""Deterministic 17-Rule SEO, Schema, CWV, and WCAG Drift Diff Engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class DriftDiffItem:
    """Single triggered drift rule comparing baseline vs current live snapshot."""

    rule_id: str
    severity: str  # "Critical" | "Warning" | "Info"
    field: str
    title: str
    old_value: Any
    new_value: Any
    remediation: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize diff item into JSON-safe dict."""
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "field": self.field,
            "title": self.title,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "remediation": self.remediation,
        }


DRIFT_RULE_IDS: tuple[str, ...] = (
    "drift-status-5xx",
    "drift-status-4xx",
    "drift-accidental-noindex",
    "drift-canonical-hijack",
    "drift-schema-deleted",
    "drift-wcag-contrast-regression",
    "drift-title-changed",
    "drift-meta-description-changed",
    "drift-h1-changed",
    "drift-h2-h3-structure-changed",
    "drift-schema-mutated",
    "drift-cwv-lcp-regression",
    "drift-cwv-inp-regression",
    "drift-cwv-cls-regression",
    "drift-wcag-target-regression",
    "drift-status-redirect-changed",
    "drift-html-digest-changed",
)


def _has_noindex(robots_directive: str | None) -> bool:
    if not robots_directive:
        return False
    lower = robots_directive.lower()
    return "noindex" in lower or "none" in lower


def _regressed_pct(old_val: Any, new_val: Any, *, min_delta: float) -> bool:
    if not isinstance(old_val, (int, float)) or not isinstance(new_val, (int, float)):
        return False
    if old_val <= 0:
        return new_val > min_delta
    return new_val > old_val * 1.15 and (new_val - old_val) > min_delta


def compute_drift_diff(
    baseline: dict[str, Any],
    current: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate all 17 deterministic drift rules comparing `baseline` vs `current`."""
    diffs: list[DriftDiffItem] = []

    old_status = baseline.get("status_code")
    new_status = current.get("status_code")

    # 1. Status 5xx (Critical)
    if new_status is None or (isinstance(new_status, int) and new_status >= 500):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-status-5xx",
                severity="Critical",
                field="status_code",
                title="Live page returning HTTP 5xx or unreachable",
                old_value=old_status,
                new_value=new_status,
                remediation="Investigate origin server/deployment errors immediately.",
            )
        )
    # 2. Status 4xx (Critical)
    elif isinstance(new_status, int) and 400 <= new_status < 500 and (
        old_status is None or old_status < 400
    ):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-status-4xx",
                severity="Critical",
                field="status_code",
                title=f"Live page regressed to HTTP {new_status}",
                old_value=old_status,
                new_value=new_status,
                remediation="Restore the route or configure a 301 redirect to the canonical URL.",
            )
        )
    # 16. Non-error status change (Info)
    elif old_status != new_status:
        diffs.append(
            DriftDiffItem(
                rule_id="drift-status-redirect-changed",
                severity="Info",
                field="status_code",
                title="HTTP response status changed",
                old_value=old_status,
                new_value=new_status,
                remediation="Confirm redirect or status code transition is intentional.",
            )
        )

    # 3. Accidental noindex (Critical)
    old_robots = baseline.get("robots_directive")
    new_robots = current.get("robots_directive")
    if not _has_noindex(old_robots) and _has_noindex(new_robots):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-accidental-noindex",
                severity="Critical",
                field="robots_directive",
                title="Accidental noindex directive added",
                old_value=old_robots,
                new_value=new_robots,
                remediation="Remove noindex from meta robots / X-Robots-Tag unless intentional.",
            )
        )

    # 4. Canonical hijack or removal (Critical)
    old_canon = baseline.get("canonical_url")
    new_canon = current.get("canonical_url")
    if old_canon != new_canon:
        diffs.append(
            DriftDiffItem(
                rule_id="drift-canonical-hijack",
                severity="Critical",
                field="canonical_url",
                title="Canonical URL changed or removed",
                old_value=old_canon,
                new_value=new_canon,
                remediation="Restore the expected self-referencing rel='canonical' URL.",
            )
        )

    # 5. Schema deleted & 11. Schema mutated
    old_schema_list = baseline.get("schema_json") or []
    new_schema_list = current.get("schema_json") or []
    old_schema_hash = baseline.get("schema_sha256")
    new_schema_hash = current.get("schema_sha256")
    if len(old_schema_list) > 0 and len(new_schema_list) == 0:
        diffs.append(
            DriftDiffItem(
                rule_id="drift-schema-deleted",
                severity="Critical",
                field="schema_json",
                title="All JSON-LD structured data blocks were deleted",
                old_value=f"{len(old_schema_list)} blocks",
                new_value="0 blocks",
                remediation="Re-inject JSON-LD structured data blocks into <head>.",
            )
        )
    elif old_schema_hash != new_schema_hash:
        diffs.append(
            DriftDiffItem(
                rule_id="drift-schema-mutated",
                severity="Warning",
                field="schema_sha256",
                title="Structured data JSON-LD payload changed",
                old_value=old_schema_hash,
                new_value=new_schema_hash,
                remediation="Validate modified JSON-LD fields against Schema.org rules.",
            )
        )

    # 6. WCAG contrast regression (Critical) & 15. WCAG target/AA regression (Warning)
    old_wcag = baseline.get("wcag_summary_json") or {}
    new_wcag = current.get("wcag_summary_json") or {}
    old_contrast = int(old_wcag.get("contrast_failures") or 0)
    new_contrast = int(new_wcag.get("contrast_failures") or 0)
    if new_contrast > old_contrast:
        diffs.append(
            DriftDiffItem(
                rule_id="drift-wcag-contrast-regression",
                severity="Critical",
                field="wcag_summary.contrast_failures",
                title="WCAG AA contrast failures increased",
                old_value=old_contrast,
                new_value=new_contrast,
                remediation="Restore >= 4.5:1 AA contrast on newly modified UI elements.",
            )
        )
    old_targets = int(old_wcag.get("target_failures") or 0)
    new_targets = int(new_wcag.get("target_failures") or 0)
    old_aa = int(old_wcag.get("aa_failures") or 0)
    new_aa = int(new_wcag.get("aa_failures") or 0)
    if new_targets > old_targets or new_aa > old_aa:
        diffs.append(
            DriftDiffItem(
                rule_id="drift-wcag-target-regression",
                severity="Warning",
                field="wcag_summary.aa_failures",
                title="WCAG 2.2 AA or touch-target failures increased",
                old_value={"aa_failures": old_aa, "target_failures": old_targets},
                new_value={"aa_failures": new_aa, "target_failures": new_targets},
                remediation="Review newly introduced accessibility/touch-target regressions.",
            )
        )

    # 7. Title changed (Warning)
    if baseline.get("title") != current.get("title"):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-title-changed",
                severity="Warning",
                field="title",
                title="<title> tag changed",
                old_value=baseline.get("title"),
                new_value=current.get("title"),
                remediation="Verify the updated <title> preserves target keywords and intent.",
            )
        )

    # 8. Meta description changed (Warning)
    if baseline.get("meta_description") != current.get("meta_description"):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-meta-description-changed",
                severity="Warning",
                field="meta_description",
                title="Meta description changed or removed",
                old_value=baseline.get("meta_description"),
                new_value=current.get("meta_description"),
                remediation="Confirm meta description remains compelling and 120–155 characters.",
            )
        )

    # 9. H1 changed & 10. H2/H3 structure changed (Warning)
    old_h = baseline.get("headings_json") or {}
    new_h = current.get("headings_json") or {}
    if (old_h.get("h1") or []) != (new_h.get("h1") or []):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-h1-changed",
                severity="Warning",
                field="headings.h1",
                title="Primary <h1> heading changed",
                old_value=old_h.get("h1") or [],
                new_value=new_h.get("h1") or [],
                remediation="Confirm single primary <h1> accurately reflects page topic.",
            )
        )
    if (old_h.get("h2") or []) != (new_h.get("h2") or []) or (old_h.get("h3") or []) != (
        new_h.get("h3") or []
    ):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-h2-h3-structure-changed",
                severity="Warning",
                field="headings.h2_h3",
                title="Subheading (H2/H3) outline changed",
                old_value={"h2": old_h.get("h2") or [], "h3": old_h.get("h3") or []},
                new_value={"h2": new_h.get("h2") or [], "h3": new_h.get("h3") or []},
                remediation="Check question-based H2/H3 AEO structure remains intact.",
            )
        )

    # 12, 13, 14. CWV regressions > 15% (LCP, INP, CLS strictly — never FID)
    old_cwv = baseline.get("cwv_json") or {}
    new_cwv = current.get("cwv_json") or {}
    if _regressed_pct(old_cwv.get("lcp_ms"), new_cwv.get("lcp_ms"), min_delta=200.0):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-cwv-lcp-regression",
                severity="Warning",
                field="cwv.lcp_ms",
                title="LCP regressed by >15% vs baseline",
                old_value=old_cwv.get("lcp_ms"),
                new_value=new_cwv.get("lcp_ms"),
                remediation="Inspect newly added render-blocking assets or unoptimized hero media.",
            )
        )
    if _regressed_pct(old_cwv.get("inp_ms"), new_cwv.get("inp_ms"), min_delta=30.0):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-cwv-inp-regression",
                severity="Warning",
                field="cwv.inp_ms",
                title="INP regressed by >15% vs baseline",
                old_value=old_cwv.get("inp_ms"),
                new_value=new_cwv.get("inp_ms"),
                remediation=(
                    "Profile main-thread event handlers and third-party JS added in release."
                ),
            )
        )
    if _regressed_pct(old_cwv.get("cls"), new_cwv.get("cls"), min_delta=0.02):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-cwv-cls-regression",
                severity="Warning",
                field="cwv.cls",
                title="CLS regressed by >15% vs baseline",
                old_value=old_cwv.get("cls"),
                new_value=new_cwv.get("cls"),
                remediation="Reserve dimensions for new above-the-fold banners or images.",
            )
        )

    # 17. HTML content digest changed (Info)
    if baseline.get("html_sha256") != current.get("html_sha256"):
        diffs.append(
            DriftDiffItem(
                rule_id="drift-html-digest-changed",
                severity="Info",
                field="html_sha256",
                title="Rendered HTML SHA-256 digest changed",
                old_value=baseline.get("html_sha256"),
                new_value=current.get("html_sha256"),
                remediation="Informational: DOM HTML changed since baseline capture.",
            )
        )

    critical_count = sum(1 for d in diffs if d.severity == "Critical")
    warning_count = sum(1 for d in diffs if d.severity == "Warning")
    info_count = sum(1 for d in diffs if d.severity == "Info")

    return {
        "critical_count": critical_count,
        "warning_count": warning_count,
        "info_count": info_count,
        "diffs": [d.to_dict() for d in diffs],
    }
