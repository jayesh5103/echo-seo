"""Shared pure-function dataclasses and helpers for EchoSEO 4-pillar engines."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Pillar = Literal["SEO", "AEO", "GEO", "WCAG"]
Severity = Literal["Critical", "High", "Medium", "Low", "Info"]
Effort = Literal["Low", "Medium", "High"]
Surface = Literal["Codebase/CMS", "Hosting/DNS", "Off-Site"]
WcagLevel = Literal["A", "AA", "AAA"]


@dataclass
class EngineFinding:
    """Normalized finding emitted by any SEO, AEO, GEO, or WCAG engine."""

    pillar: Pillar
    category: str
    rule_id: str
    severity: Severity
    title: str
    evidence: str
    recommendation: str
    effort: Effort
    surface: Surface
    verify_check: str
    page_url: str | None = None
    wcag_level: WcagLevel | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding into a plain JSON-safe dictionary."""
        return {
            "pillar": self.pillar,
            "category": self.category,
            "rule_id": self.rule_id,
            "severity": self.severity,
            "wcag_level": self.wcag_level,
            "title": self.title,
            "evidence": self.evidence,
            "recommendation": self.recommendation,
            "effort": self.effort,
            "surface": self.surface,
            "verify_check": self.verify_check,
            "page_url": self.page_url,
        }


@dataclass
class EngineResult:
    """Output bundle from evaluating a pillar or sub-engine."""

    pillar: Pillar
    score: float | None
    subscores: dict[str, float | None] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    findings: list[EngineFinding] = field(default_factory=list)


SEVERITY_PENALTIES: dict[str, float] = {
    "Critical": 18.0,
    "High": 10.0,
    "Medium": 5.0,
    "Low": 2.0,
    "Info": 0.0,
}


def compute_deduction_score(
    findings: list[EngineFinding],
    *,
    base: float = 100.0,
    cap_per_rule: float = 25.0,
    floor: float = 0.0,
) -> float:
    """Compute a deterministic 0-100 score from findings with per-rule penalty caps."""
    rule_totals: dict[str, float] = {}
    for finding in findings:
        penalty = SEVERITY_PENALTIES.get(finding.severity, 0.0)
        if penalty <= 0.0:
            continue
        prev = rule_totals.get(finding.rule_id, 0.0)
        rule_totals[finding.rule_id] = min(cap_per_rule, prev + penalty)

    total_deduction = sum(rule_totals.values())
    return round(max(floor, min(100.0, base - total_deduction)), 1)
