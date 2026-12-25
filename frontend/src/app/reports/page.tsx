"use client";

import React, { useEffect, useState } from "react";
import { ArrowRight, BarChart3 } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui";
import { GlassButton } from "@/components/ui/GlassButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";

interface ReportDto {
  id: string;
  audit_id: string;
  report_type: string;
  status: string;
  file_url: string | null;
  file_size: number | null;
  generated_at: string;
  download_count: number;
  audit: { id: string; target_url: string; pages_crawled: number };
}

interface ReportResponse {
  status: string;
  target_url: string;
  created_at: string | null;
  updated_at: string | null;
}

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest<ReportDto[]>("/api/v1/reports");
        if (!active) return;
        setReports(data);
      } catch (err: unknown) {
        if (!active) return;
        if (err instanceof Error && "status" in err && (err as { status?: number }).status === 401) {
          setError("Sign in to access reports.");
        } else {
          setError(err instanceof Error ? err.message : "Failed to load reports.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  async function handleRegenerate(reportId: string) {
    setLoading(true);
    try {
      await apiRequest("/api/v1/reports", {
        method: "POST",
        body: JSON.stringify({ audit_id: reportId, report_type: "executive" }),
      });
      setLoading(false);
      window.location.reload();
    } catch (err: unknown) {
      setLoading(false);
      setError(err instanceof Error ? err.message : "Failed to generate report.");
    }
  }

  if (loading) {
    return (
      <AppShell title="Reports" subtitle="Your audit reports">
        <div className="grid gap-4 sm:grid-cols-3">
          <SkeletonBlock className="h-56" />
          <SkeletonBlock className="h-56" />
          <SkeletonBlock className="h-56" />
        </div>
      </AppShell>
    );
  }

  if (error) {
    return (
      <AppShell title="Reports" subtitle="Your audit reports">
        <GlassCard>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <StatusBadge tone="warn" label="Authentication Required" />
              <p className="text-sm text-[var(--text-secondary)] pt-1">{error}</p>
            </div>
            <GlassButton href="/auth/login" variant="primary">
              Sign In
            </GlassButton>
          </div>
        </GlassCard>
      </AppShell>
    );
  }

  return (
    <AppShell
      title="Reports"
      subtitle="Your audit reports and executive summaries"
      primaryAction={
        <GlassButton variant="secondary">
          <ArrowRight className="w-4 h-4" />
          <span>New Audit</span>
        </GlassButton>
      }
    >
      <div className="space-y-6">
        {reports.length === 0 ? (
          <GlassCard className="flex flex-col items-center text-center py-20">
            <div className="flex items-center justify-center gap-2 mb-4">
              <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--surface-glass-3)] border border-[var(--border-subtle)]">
                <BarChart3 className="w-5 h-5 text-[var(--text-secondary)]" />
              </div>
            </div>
            <h3 className="text-lg font-semibold text-white">No reports yet</h3>
            <p className="text-sm text-[var(--text-secondary)]">Run your first audit to generate an executive report.</p>
            <GlassButton variant="primary" onClick={() => window.location.href = "/audits/new"} className="mt-6">
              Run First Audit
            </GlassButton>
          </GlassCard>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {reports.map((report) => (
              <GlassCard key={report.id} className="p-5">
                <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                  <div className="flex items-center gap-2">
                    <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--surface-glass-3)] border border-[var(--border-subtle)]">
                      <BarChart3 className="w-5 h-5 text-[var(--text-secondary)]" />
                    </div>
                    <h3 className="text-sm font-semibold text-white truncate max-w-[200px]">
                      {report.report_type.charAt(0).toUpperCase() + report.report_type.slice(1)} Report
                    </h3>
                  </div>
                  <StatusBadge tone={report.status === "completed" ? "pass" : "info"} label={report.status} />
                </div>
                <div className="space-y-2">
                  <p className="text-xs text-[var(--text-secondary)]">
                    Generated {new Date(report.generated_at).toLocaleDateString()}
                  </p>
                  <p className="text-xs text-[var(--text-muted)] font-mono">{report.audit_id}</p>
                </div>
                <div className="flex items-center justify-between pt-4 border-t border-[var(--border-subtle)]">
                  <GlassButton variant="secondary" onClick={() => {
                    window.location.href = report.file_url || `/reports/${report.id}`;
                  }}>
                    View Report
                  </GlassButton>
                  <GlassButton variant="ghost" onClick={() => handleRegenerate(report.id)}>
                    Regenerate
                  </GlassButton>
                </div>
              </GlassCard>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
