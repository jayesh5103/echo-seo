"use client";

import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { ScoreRing } from "@/components/ui/ScoreRing";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  ExecutiveEnvelopeDto,
  apiRequest,
} from "@/lib/api";
import { PlainEnglishIssueCard } from "@/components/PlainEnglishIssueCard";

export default function AuditReportPage() {
  const [envelope, setEnvelope] = useState<ExecutiveEnvelopeDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const auditId = window.location.pathname.split("/").pop() ?? "";

  useEffect(() => {
    let active = true;
    async function load() {
      if (!auditId) return;
      setLoading(true);
      try {
        const data = await apiRequest<ExecutiveEnvelopeDto>(
          `/api/v1/reports/executive/${auditId}?format=html`
        );
        if (!active) return;
        setEnvelope(data);
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load report.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [auditId]);

  const handleDownloadPDF = () => {
    window.open(`/api/v1/reports/executive/${auditId}?format=pdf`, "_blank");
  };

  if (loading) {
    return (
      <AppShell title="Audit Report" subtitle="Plain-English findings & recommendations">
        <div className="space-y-4">
          <SkeletonBlock className="h-32" />
          <SkeletonBlock className="h-64" />
        </div>
      </AppShell>
    );
  }

  if (error || !envelope) {
    return (
      <AppShell title="Audit Report" subtitle="Plain-English findings & recommendations">
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">
            {error ?? "Report not found."}
          </p>
          <PillButton href="/dashboard">Back to Dashboard</PillButton>
        </GlassCard>
      </AppShell>
    );
  }

  const scores = envelope.scores;
  const topPriorities = envelope.top_priorities ?? [];
  const allFindings = envelope.findings ?? [];

  return (
    <AppShell
      title="Audit Report"
      subtitle={envelope.target_url}
      primaryAction={
        <PillButton
          variant="secondary"
          onClick={handleDownloadPDF}
          ariaLabel="Download PDF report"
        >
          <Download className="h-4 w-4" aria-hidden="true" />
          <span>Download PDF</span>
        </PillButton>
      }
    >
      <div className="space-y-6">
        <GlassCard variant="elevated">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <StatusBadge
                  tone={
                    envelope.status === "completed" ? "pass" : "info"
                  }
                  label={envelope.status.toUpperCase()}
                />
                <span className="text-xs text-[var(--text-secondary)]">
                  {envelope.pages_crawled} pages audited
                </span>
              </div>
              <p className="text-sm text-[var(--text-secondary)]">
                {envelope.impact_summary}
              </p>
            </div>
            <div className="flex flex-wrap gap-4">
              <ScoreRing label="Health" score={scores.health} size={72} />
              <ScoreRing label="SEO" score={scores.seo} size={72} />
              <ScoreRing label="AEO" score={scores.aeo} size={72} />
              <ScoreRing label="GEO" score={scores.geo} size={72} />
              <ScoreRing label="WCAG 2.2" score={scores.wcag} size={72} />
            </div>
          </div>
        </GlassCard>

        <GlassCard>
          <div className="flex items-center justify-between pb-4 border-b border-[var(--border-subtle)]">
            <h2 className="text-lg font-semibold text-white">
              Top Priorities to Fix First
            </h2>
            <span className="text-xs text-[var(--text-secondary)]">
              {topPriorities.length} items
            </span>
          </div>
          {topPriorities.length === 0 ? (
            <p className="py-6 text-sm text-[var(--text-secondary)] text-center">
              No top-priority issues. Your site is in great shape!
            </p>
          ) : (
            <div className="space-y-3">
              {topPriorities.map((f) => (
                <PlainEnglishIssueCard
                  key={f.id}
                  finding={f as never}
                />
              ))}
            </div>
          )}
        </GlassCard>

        <GlassCard>
          <div className="flex items-center justify-between pb-4 border-b border-[var(--border-subtle)]">
            <div className="space-y-1">
              <h2 className="text-lg font-semibold text-white">
                All Findings ({allFindings.length})
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Plain-English explanations for every issue found
              </p>
            </div>
          </div>
          {allFindings.length === 0 ? (
            <p className="py-6 text-sm text-[var(--text-secondary)] text-center">
              No findings to display.
            </p>
          ) : (
            <div className="space-y-3">
              {allFindings.map((f) => (
                <PlainEnglishIssueCard
                  key={f.id}
                  finding={f as never}
                />
              ))}
            </div>
          )}
        </GlassCard>
      </div>
    </AppShell>
  );
}
