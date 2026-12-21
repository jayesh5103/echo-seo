"use client";

import React, { useEffect, useState } from "react";
import { ArrowRight, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  ApiError,
  DashboardSummaryDto,
  apiRequest,
  formatScore,
} from "@/lib/api";
import { PlainEnglishIssueCard } from "@/components/PlainEnglishIssueCard";
import { KpiCard } from "@/components/KpiCard";
import { HealthTrendChart } from "@/components/HealthTrendChart";
import { CategoryScoreChart } from "@/components/CategoryScoreChart";
import { SeverityDistributionChart } from "@/components/SeverityDistributionChart";

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummaryDto | null>(null);
  const [selectedPropertyId, setSelectedPropertyId] = useState<string | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest<DashboardSummaryDto>(
          `/api/v1/dashboard/summary${selectedPropertyId ? `?property_id=${selectedPropertyId}` : ""}`
        );
        if (!active) return;
        setSummary(data);
        if (data.properties.length > 0 && !selectedPropertyId) {
          setSelectedPropertyId(data.properties[0].id);
        }
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setError("Sign in to access your dashboard.");
        } else {
          setError(err instanceof Error ? err.message : "Failed to load dashboard.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [selectedPropertyId]);

  const propsList = summary?.properties ?? [];
  const selectedProp = propsList.find((p) => p.id === selectedPropertyId) ?? null;

  const latest = selectedProp ?? null;

  if (loading) {
    return (
      <AppShell title="Dashboard" subtitle="Your site health at a glance">
        <div className="grid gap-4 md:grid-cols-4">
          <SkeletonBlock className="h-48" />
          <SkeletonBlock className="h-48" />
          <SkeletonBlock className="h-48" />
          <SkeletonBlock className="h-48" />
          <SkeletonBlock className="h-64" />
          <SkeletonBlock className="h-64" />
        </div>
      </AppShell>
    );
  }

  if (error) {
    return (
      <AppShell title="Dashboard" subtitle="Your site health at a glance">
        <GlassCard>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <StatusBadge tone="warn" label="Authentication Required" />
              <p className="text-sm text-[var(--text-secondary)] pt-1">{error}</p>
            </div>
            <PillButton href="/auth/login">Sign In</PillButton>
          </div>
        </GlassCard>
      </AppShell>
    );
  }

  if (propsList.length === 0) {
    return (
      <AppShell title="Dashboard" subtitle="Your site health at a glance">
        <GlassCard>
          <div className="flex flex-col items-start gap-4 py-4">
            <StatusBadge tone="info" label="No Properties Yet" />
            <h2 className="text-xl font-semibold text-white">
              Add your first website, blog, or store
            </h2>
            <p className="max-w-xl text-sm text-[var(--text-secondary)]">
              EchoSEO crawls your site, scores all 4 pillars, and pairs findings
              with plain-English explanations anyone can understand.
            </p>
            <PillButton href="/properties/new">
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
              <span>Add First Property</span>
            </PillButton>
          </div>
        </GlassCard>
      </AppShell>
    );
  }

  const allQuickWins = summary?.quick_wins ?? [];
  const totalIssues = summary?.total_issues ?? 0;
  const overallHealth = summary?.overall_health;

  return (
    <AppShell
      title="Dashboard"
      subtitle="Your site health at a glance"
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            onClick={() => {
              setLoading(true);
              window.location.reload();
            }}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Refresh</span>
          </PillButton>
          <PillButton href="/properties/new" variant="secondary">
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
            <span>Add Property</span>
          </PillButton>
        </div>
      }
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Properties">
          {propsList.map((p) => (
            <button
              key={p.id}
              type="button"
              role="tab"
              aria-selected={p.id === selectedPropertyId}
              onClick={() => setSelectedPropertyId(p.id)}
              className={`min-h-[44px] rounded-full px-4 text-sm font-medium transition-colors border ${
                p.id === selectedPropertyId
                  ? "bg-white/10 text-white border-[var(--border-default)]"
                  : "border-transparent text-[var(--text-secondary)] hover:text-white hover:bg-white/5"
              }`}
            >
              {p.name}
            </button>
          ))}
        </div>
        <PillButton href="/properties/new" variant="secondary">
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
          <span>New Property</span>
        </PillButton>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <KpiCard
          label="Overall Health"
          value={formatScore(overallHealth ?? 0)}
          sublabel={latest ? `${latest.pages_crawled} pages audited` : "No audits yet"}
          trend={
            overallHealth != null && overallHealth >= 85
              ? "up"
              : overallHealth != null && overallHealth < 65
                ? "down"
                : "neutral"
          }
          trendValue={
            overallHealth != null ? `${overallHealth}/100` : "—"
          }
        />
        <KpiCard
          label="Critical Issues"
          value={summary?.severity_counts.critical ?? 0}
          sublabel="Needs immediate attention"
          trend={summary?.severity_counts.critical ?? 0 > 0 ? "down" : "up"}
          trendValue={
            summary?.severity_counts.critical ?? 0 > 0
              ? "Action needed"
              : "All clear"
          }
        />
        <KpiCard
          label="SEO Score"
          value={formatScore(latest?.latest_seo_score)}
          sublabel="Classic search visibility"
        />
        <KpiCard
          label="WCAG 2.2 Score"
          value={formatScore(latest?.latest_wcag_score)}
          sublabel="Accessibility compliance"
        />
      </div>

      <div className="space-y-6">
        <div className="grid gap-4 md:grid-cols-4">
          <GlassCard className="md:col-span-2">
            <div className="flex items-center justify-between pb-4 border-b border-[var(--border-subtle)]">
              <h2 className="text-lg font-semibold text-white">Health Trend (30 Days)</h2>
              <span className="text-xs text-[var(--text-secondary)]">
                Health score over time
              </span>
            </div>
            <HealthTrendChart data={summary?.trend ?? []} />
          </GlassCard>
          <GlassCard className="md:col-span-2">
            <div className="flex items-center justify-between pb-4 border-b border-[var(--border-subtle)]">
              <h2 className="text-lg font-semibold text-white">4-Pillar Scores</h2>
              <span className="text-xs text-[var(--text-secondary)]">
                SEO · AEO · GEO · WCAG
              </span>
            </div>
            <CategoryScoreChart
              seo={latest?.latest_seo_score ?? null}
              aeo={latest?.latest_aeo_score ?? null}
              geo={latest?.latest_geo_score ?? null}
              wcag={latest?.latest_wcag_score ?? null}
            />
          </GlassCard>
          <GlassCard className="md:col-span-2">
            <div className="flex items-center justify-between pb-4 border-b border-[var(--border-subtle)]">
              <h2 className="text-lg font-semibold text-white">Issue Severity</h2>
              <span className="text-xs text-[var(--text-secondary)]">
                {totalIssues} total issues
              </span>
            </div>
            <SeverityDistributionChart counts={summary?.severity_counts ?? { critical: 0, high: 0, medium: 0, low: 0, info: 0 }} />
          </GlassCard>
          <GlassCard className="md:col-span-2 flex flex-col justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-white">Quick Wins</h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Start here — low effort, high impact
              </p>
            </div>
            {allQuickWins.length === 0 ? (
              <p className="py-6 text-sm text-[var(--text-secondary)] text-center">
                No quick wins identified. Your site looks great!
              </p>
            ) : (
              <div className="space-y-3">
                {allQuickWins.slice(0, 5).map((f) => (
                  <PlainEnglishIssueCard
                    key={f.id}
                    finding={f as never}
                  />
                ))}
              </div>
            )}
          </GlassCard>
        </div>

        <GlassCard>
          <div className="flex items-center justify-between pb-4 border-b border-[var(--border-subtle)]">
            <div className="space-y-1">
              <h2 className="text-lg font-semibold text-white">All Findings</h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Plain-English explanations for every issue
              </p>
            </div>
          </div>
          <p className="py-6 text-sm text-[var(--text-secondary)] text-center">
            Click on any audit from the Workspace to view detailed findings with
            plain-English explanations and fix instructions.
          </p>
        </GlassCard>
      </div>
    </AppShell>
  );
}
