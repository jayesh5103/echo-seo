"""Markdown report exporters (`FULL-AUDIT-REPORT.md` and `ACTION-PLAN.md`)."""

from __future__ import annotations

from typing import Any


def _fmt_score(val: Any) -> str:
    return f"{val:.1f}" if isinstance(val, (int, float)) else "—"


def export_full_audit_markdown(envelope: dict[str, Any]) -> str:
    """Render `FULL-AUDIT-REPORT.md` from a validated audit envelope."""
    scores = envelope.get("scores") or {}
    lines = [
        f"# EchoSEO Audit Report — {envelope.get('target_url', '')}",
        "",
        f"- **Audit ID:** `{envelope.get('audit_id', '')}`",
        f"- **Status:** `{envelope.get('status', '')}`",
        f"- **Pages Crawled:** {len(envelope.get('pages') or [])}",
        "",
        "## Executive Scorecard",
        "",
        "| Pillar | Score (0–100) |",
        "|---|---|",
        f"| **Overall Health** | **{_fmt_score(scores.get('health'))}** |",
        f"| Classic SEO | {_fmt_score(scores.get('seo'))} |",
        f"| Answer Engine Optimization (AEO) | {_fmt_score(scores.get('aeo'))} |",
        f"| Generative Engine Optimization (GEO) | {_fmt_score(scores.get('geo'))} |",
        f"| WCAG 2.2 Accessibility | {_fmt_score(scores.get('wcag'))} |",
        "",
        "## Category Weights (Renormalized)",
        "",
        "| Category | Score | Effective Weight |",
        "|---|---|---|",
    ]
    cat_scores = envelope.get("category_scores") or {}
    weights = envelope.get("effective_weights") or {}
    for key, val in cat_scores.items():
        w = weights.get(key)
        w_str = f"{round(float(w) * 100, 1)}%" if isinstance(w, (int, float)) else "Unmeasured"
        lines.append(f"| `{key}` | {_fmt_score(val)} | {w_str} |")

    lines.extend(["", "## Findings by Pillar", ""])
    findings = envelope.get("findings") or []
    for pillar in ("SEO", "AEO", "GEO", "WCAG"):
        p_items = [f for f in findings if f.get("pillar") == pillar]
        lines.append(f"### {pillar} ({len(p_items)} findings)")
        lines.append("")
        if not p_items:
            lines.append("_No issues detected in this pillar._")
            lines.append("")
            continue
        for item in p_items[:60]:
            sev = item.get("severity", "Info")
            lines.append(f"- **[{sev}] {item.get('title', '')}** (`{item.get('rule_id', '')}`)")
            lines.append(f"  - Evidence: {item.get('evidence', '')}")
            lines.append(f"  - Fix: {item.get('recommendation', '')}")
            lines.append(f"  - Verify: {item.get('verify_check', '')}")
        lines.append("")

    return "\n".join(lines)


def export_action_plan_markdown(envelope: dict[str, Any]) -> str:
    """Render prioritized `ACTION-PLAN.md` with effort, surface, and verify checks."""
    lines = [
        f"# EchoSEO Prioritized Action Plan — {envelope.get('target_url', '')}",
        "",
        "| Priority | Pillar | Severity | Effort | Surface | Action | Verify Check |",
        "|---|---|---|---|---|---|---|",
    ]
    priorities = envelope.get("top_priorities") or []
    for idx, p in enumerate(priorities, start=1):
        title = str(p.get("title", "")).replace("|", "/")
        verify = str(p.get("verify_check", "")).replace("|", "/")
        lines.append(
            f"| {idx} | {p.get('pillar', '')} | {p.get('severity', '')} | "
            f"{p.get('effort', '')} | {p.get('surface', '')} | {title} | {verify} |"
        )
    if not priorities:
        lines.append("| — | — | Info | — | — | No actionable issues found | — |")
    lines.append("")
    return "\n".join(lines)
