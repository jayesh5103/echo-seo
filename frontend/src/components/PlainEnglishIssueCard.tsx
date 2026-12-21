import React from "react";

import { StatusBadge, BadgeTone } from "@/components/ui/StatusBadge";

function severityTone(sev: string): BadgeTone {
  if (sev === "Critical" || sev === "High") return "critical";
  if (sev === "Medium") return "warn";
  return "info";
}

interface PlainEnglishIssueCardProps {
  finding: {
    id: string;
    pillar: "SEO" | "AEO" | "GEO" | "WCAG";
    category: string;
    severity: "Critical" | "High" | "Medium" | "Low" | "Info";
    rule_id: string;
    title: string;
    evidence: string;
    recommendation: string;
    effort: string;
    surface: string;
    verify_check: string;
    is_resolved: boolean;
    plain_english: {
      title: string;
      what_it_means: string;
      why_it_matters: string;
      how_to_fix: string;
      business_impact: string;
      fix_effort: string;
      estimated_traffic_impact: string;
    };
  };
  onToggleResolved?: (id: string) => void;
}

export function PlainEnglishIssueCard({
  finding,
  onToggleResolved,
}: PlainEnglishIssueCardProps) {
  const pe = finding.plain_english;

  return (
    <div className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge
            tone={severityTone(finding.severity)}
            label={finding.severity}
          />
          <span className="text-xs font-semibold text-[var(--accent-lavender)]">
            {finding.pillar} · {finding.category}
          </span>
        </div>
        {onToggleResolved ? (
          <button
            type="button"
            onClick={() => onToggleResolved(finding.id)}
            className="min-h-[44px] rounded-full border border-[var(--border-default)] px-3.5 text-xs font-medium text-white hover:bg-white/10"
          >
            {finding.is_resolved ? "Resolved ✓" : "Mark Resolved"}
          </button>
        ) : null}
      </div>

      <h2 className="text-base font-semibold text-white">{pe.title}</h2>

      <div className="grid gap-3 text-sm">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1">
            What this means
          </p>
          <p className="text-white/90 leading-relaxed">{pe.what_it_means}</p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1">
            Why it matters
          </p>
          <p className="text-white/90 leading-relaxed">{pe.why_it_matters}</p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1">
            How to fix
          </p>
          <p className="text-white/90 leading-relaxed">{pe.how_to_fix}</p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1">
            Business impact
          </p>
          <p className="text-white/90 leading-relaxed">{pe.business_impact}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-[var(--border-subtle)]">
        <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
          <span className="font-semibold">Fix effort:</span>
          <span className="capitalize">{pe.fix_effort}</span>
        </div>
        <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
          <span className="font-semibold">Traffic impact:</span>
          <span className="capitalize">{pe.estimated_traffic_impact}</span>
        </div>
        <div className="flex items-center gap-2 text-xs font-mono text-[var(--accent-mint)]">
          <span className="font-semibold text-[var(--text-muted)]">Verify:</span>
          {finding.verify_check}
        </div>
      </div>
    </div>
  );
}
