"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui";
import { GlassButton } from "@/components/ui/GlassButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { ChangeHistoryTable } from "@/components/ChangeHistoryTable";
import { AuditRunDto, apiRequest } from "@/lib/api";

type ReportDetailDto = AuditRunDto & { audit_id?: string };

export default function ReportPage() {
  const params = useParams<{ id: string }>();
  const auditId = params?.id ?? "";
  const [report, setReport] = useState<ReportDetailDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!auditId) return;
      setLoading(true);
      try {
        const reportRes = await apiRequest<ReportDetailDto>(`/api/v1/audits/${auditId}`);
        if (!active) return;
        setReport(reportRes);
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Report not found.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [auditId]);

  if (loading) {
    return (
      <AppShell title="Report" subtitle="Executive Audit Report">
        <div className="space-y-4">
          <SkeletonBlock className="h-32" />
          <SkeletonBlock className="h-64" />
        </div>
      </AppShell>
    );
  }

  if (error || !report) {
    return (
      <AppShell title="Report" subtitle="Executive Audit Report">
        <GlassCard>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <StatusBadge tone="critical" label="Not Found" />
              <p className="text-sm text-[var(--text-secondary)] pt-1">{error ?? "Report not found."}</p>
            </div>
            <GlassButton href="/reports" variant="secondary">
              Back to Reports
            </GlassButton>
          </div>
        </GlassCard>
      </AppShell>
    );
  }

  return (
    <AppShell
      title="Report"
      subtitle={`${report.audit_id ?? report.id} · Executive Report`}
      primaryAction={
        <div className="flex items-center gap-3">
          <GlassButton
            variant="secondary"
            onClick={() => {
              if (report.id) {
                window.location.href = `/api/v1/reports/executive/${report.id}?format=pdf`;
              }
            }}
          >
            Download PDF
          </GlassButton>
          <GlassButton href="/reports" variant="secondary">
            Back to Reports
          </GlassButton>
        </div>
      }
    >
      <div className="space-y-6">
        <GlassCard variant="elevated">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <StatusBadge tone={report.status === "completed" ? "pass" : "info"} label={report.status} />
              <span className="text-xs text-[var(--text-secondary)]">Audit ID: {report.id}</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-[var(--text-secondary)]">Last checked:</span>
              <span className="text-xs text-[var(--text-muted)] font-mono">{new Date(report.created_at).toLocaleDateString()}</span>
            </div>
          </div>
        </GlassCard>

        <GlassCard className="flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white">Report Summary</h2>
            <span className="text-xs text-[var(--text-muted)]">Generated {new Date(report.created_at).toLocaleDateString()}</span>
          </div>
          <div className="flex items-center justify-between pt-4 border-t border-[var(--border-subtle)]">
            <GlassButton variant="secondary" onClick={() => {
              if (report.id) {
                window.location.href = `/api/v1/reports/executive/${report.id}?format=pdf`;
              }
            }}>
              Download PDF
            </GlassButton>
          </div>
        </GlassCard>

        <GlassCard className="flex flex-col justify-between gap-4">
          <ChangeHistoryTable changes={[]} />
        </GlassCard>
      </div>
    </AppShell>
  );
}
