"use client";

import React, { useEffect, useState } from "react";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  CompetitorDto,
  CompetitorSnapshotDto,
  CompetitorKeywordGapDto,
  apiRequest,
  formatScore,
} from "@/lib/api";
import { CompetitorTrendChart } from "@/components/CompetitorTrendChart";
import { KeywordGapTable } from "@/components/KeywordGapTable";

export default function CompetitorDetailPage() {
  // Next.js 15: params is a Promise. Read competitor ID from pathname.
  const competitorId = window.location.pathname.split("/").pop() ?? "";
  const [competitor, setCompetitor] = useState<CompetitorDto | null>(null);
  const [snapshots, setSnapshots] = useState<CompetitorSnapshotDto[]>([]);
  const [gaps, setGaps] = useState<CompetitorKeywordGapDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!competitorId) return;
      setLoading(true);
      setError(null);
      try {
        const [compRes, snapRes, gapsRes] = await Promise.all([
          apiRequest<CompetitorDto>(`/api/v1/competitors/${competitorId}`),
          apiRequest<CompetitorSnapshotDto[]>(
            `/api/v1/competitors/${competitorId}/snapshots?limit=30`
          ),
          apiRequest<CompetitorKeywordGapDto[]>(
            `/api/v1/competitors/${competitorId}/gaps`
          ),
        ]);
        if (!active) return;
        setCompetitor(compRes);
        setSnapshots(snapRes);
        setGaps(gapsRes);
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load competitor.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [competitorId]);

  // Refresh when a new gap is added
  useEffect(() => {
    const handler = () => {
      void apiRequest<CompetitorKeywordGapDto[]>(
        `/api/v1/competitors/${competitorId}/gaps`
      ).then((data) => setGaps(data));
    };
    window.addEventListener("competitor-gap-added", handler);
    return () => window.removeEventListener("competitor-gap-added", handler);
  }, [competitorId]);

  const handleRefresh = async () => {
    setLoading(true);
    try {
      const [compRes, snapRes, gapsRes] = await Promise.all([
        apiRequest<CompetitorDto>(`/api/v1/competitors/${competitorId}`),
        apiRequest<CompetitorSnapshotDto[]>(
          `/api/v1/competitors/${competitorId}/snapshots?limit=30`
        ),
        apiRequest<CompetitorKeywordGapDto[]>(
          `/api/v1/competitors/${competitorId}/gaps`
        ),
      ]);
      setCompetitor(compRes);
      setSnapshots(snapRes);
      setGaps(gapsRes);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  };

  const handleCrawl = async () => {
    try {
      await apiRequest(`/api/v1/competitors/${competitorId}/crawl`, {
        method: "POST",
      });
      await handleRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Crawl failed.");
    }
  };

  if (loading) {
    return (
      <AppShell title="Competitor Detail" subtitle="Competitor analysis">
        <div className="space-y-4">
          <SkeletonBlock className="h-32" />
          <SkeletonBlock className="h-64" />
          <SkeletonBlock className="h-64" />
        </div>
      </AppShell>
    );
  }

  if (error || !competitor) {
    return (
      <AppShell title="Competitor Detail" subtitle="Competitor analysis">
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">
            {error ?? "Competitor not found."}
          </p>
          <PillButton href="/competitors">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Competitors</span>
          </PillButton>
        </GlassCard>
      </AppShell>
    );
  }

  const snap = competitor.latest_snapshot;

  return (
    <AppShell
      title={competitor.name}
      subtitle={competitor.domain}
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            variant="secondary"
            onClick={handleCrawl}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Crawl Now</span>
          </PillButton>
          <PillButton
            variant="secondary"
            onClick={handleRefresh}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Refresh</span>
          </PillButton>
          <PillButton href="/competitors" variant="ghost">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back</span>
          </PillButton>
        </div>
      }
    >
      <div className="space-y-6">
        {/* Header score cards */}
        <div className="grid gap-4 md:grid-cols-4">
          <GlassCard className="md:col-span-2">
            <div className="flex items-center justify-between">
              <div className="space-y-1">
                <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Competitor
                </p>
                <h2 className="text-lg font-semibold text-white">{competitor.name}</h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  {competitor.domain}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge
                  tone={
                    snap?.captured_at ? "pass" : "info"
                  }
                  label={
                    snap?.captured_at
                      ? `Crawled ${new Date(snap.captured_at).toLocaleDateString()}`
                      : "Not Crawled"
                  }
                />
              </div>
            </div>
          </GlassCard>
          <GlassCard variant="mint" className="flex flex-col justify-between gap-4">
            <span className="text-xs font-semibold uppercase tracking-wider text-[var(--accent-mint-text)]">
              SEO Score
            </span>
            <div className="text-5xl font-bold tabular-nums text-[var(--accent-mint-text)]">
              {formatScore(snap?.seo_score ?? null)}
            </div>
            <p className="text-xs text-[var(--accent-mint-text)]">
              Search visibility
            </p>
          </GlassCard>
          <GlassCard className="flex flex-col justify-between gap-4">
            <span className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              WCAG 2.2
            </span>
            <div className="text-5xl font-bold tabular-nums text-white">
              {formatScore(snap?.wcag_score ?? null)}
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              Accessibility
            </p>
          </GlassCard>
          <GlassCard className="flex flex-col justify-between gap-4">
            <span className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              GEO / AI
            </span>
            <div className="text-5xl font-bold tabular-nums text-white">
              {formatScore(snap?.geo_score ?? null)}
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              AI citability
            </p>
          </GlassCard>
        </div>

        <div className="space-y-6">
          {/* Trend chart */}
          <GlassCard className="md:col-span-8 lg:col-span-6">
            <div className="flex items-center justify-between pb-4 border-b border-[var(--border-subtle)]">
              <h2 className="text-lg font-semibold text-white">Score Trend</h2>
              <span className="text-xs text-[var(--text-secondary)]">
                SEO · WCAG · GEO over time
              </span>
            </div>
            <CompetitorTrendChart snapshots={snapshots} />
          </GlassCard>

          {/* Snapshot details */}
          <GlassCard className="md:col-span-4 lg:col-span-3">
            <h2 className="text-lg font-semibold text-white mb-4">
              Latest Snapshot
            </h2>
            <div className="space-y-4">
              <div className="flex items-center justify-between gap-4 p-3 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
                <span className="text-xs text-[var(--text-secondary)]">
                  Title
                </span>
                <p className="text-sm font-medium text-white truncate max-w-xs">
                  {snap?.title ?? "—"}
                </p>
              </div>
              <div className="flex items-center justify-between gap-4 p-3 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
                <span className="text-xs text-[var(--text-secondary)]">
                  H1
                </span>
                <p className="text-sm font-medium text-white truncate max-w-xs">
                  {snap?.h1 ?? "—"}
                </p>
              </div>
              <div className="flex items-center justify-between gap-4 p-3 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
                <span className="text-xs text-[var(--text-secondary)]">
                  Word Count
                </span>
                <span className="text-sm font-mono text-[var(--accent-mint)]">
                  {snap?.word_count ?? 0}
                </span>
              </div>
              <div className="flex items-center justify-between gap-4 p-3 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
                <span className="text-xs text-[var(--text-secondary)]">
                  Schema Markup
                </span>
                <StatusBadge
                  tone={snap?.has_schema ? "pass" : "warn"}
                  label={snap?.has_schema ? "Detected" : "None Found"}
                />
              </div>
            </div>
          </GlassCard>

          {/* Keyword gaps */}
          <GlassCard className="md:col-span-12 lg:col-span-6">
            <KeywordGapTable competitorId={competitorId} gaps={gaps} />
          </GlassCard>
        </div>
      </div>
    </AppShell>
  );
}
