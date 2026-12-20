"use client";

import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  PropertyDto,
  apiRequest,
  formatMetric,
  formatScore,
} from "@/lib/api";

interface QuickWin {
  query: string;
  page_url: string;
  clicks: number;
  impressions: number;
  ctr: number;
  position: number;
  potential_extra_clicks: number;
}

interface CorrelationRow {
  path: string;
  ga4_sessions: number;
  ga4_ai_sessions: number;
  gsc_clicks: number;
  gsc_impressions: number;
  seo_score: number | null;
  aeo_score: number | null;
  geo_score: number | null;
  wcag_score: number | null;
}

export default function TelemetryPage() {
  const [properties, setProperties] = useState<PropertyDto[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [quickWins, setQuickWins] = useState<QuickWin[]>([]);
  const [gscTotals, setGscTotals] = useState<{
    clicks?: number;
    impressions?: number;
    ctr?: number;
    position?: number;
  }>({});
  const [gscCaveat, setGscCaveat] = useState<string | null>(null);
  const [ga4Channels, setGa4Channels] = useState<
    Record<string, { sessions: number; users: number; conversions: number }>
  >({});
  const [ga4Caveat, setGa4Caveat] = useState<string | null>(null);
  const [correlation, setCorrelation] = useState<CorrelationRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadCached = useCallback(async (propId: string) => {
    try {
      const [gsc, ga4, corr] = await Promise.all([
        apiRequest<{
          totals: {
            clicks?: number;
            impressions?: number;
            ctr?: number;
            position?: number;
          };
          quick_wins: QuickWin[];
          caveat: { has_logging_caveat: boolean; message: string };
        }>(`/api/v1/google/gsc/analytics?property_id=${propId}`),
        apiRequest<{
          channel_totals: Record<
            string,
            { sessions: number; users: number; conversions: number }
          >;
          caveat: string;
        }>(`/api/v1/google/ga4/analytics?property_id=${propId}`),
        apiRequest<{ rows: CorrelationRow[] }>(
          `/api/v1/google/ga4/correlation?property_id=${propId}`
        ),
      ]);
      setGscTotals(gsc.totals);
      setQuickWins(gsc.quick_wins);
      setGscCaveat(gsc.caveat.message);
      setGa4Channels(ga4.channel_totals);
      setGa4Caveat(ga4.caveat);
      setCorrelation(corr.rows);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load telemetry");
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function init() {
      setLoading(true);
      try {
        const props = await apiRequest<PropertyDto[]>("/api/v1/properties");
        if (!active) return;
        setProperties(props);
        if (props.length > 0) {
          setSelectedId(props[0].id);
          await loadCached(props[0].id);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Sign in to view Google telemetry");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, [loadCached]);

  async function handleSync() {
    if (!selectedId) return;
    setSyncing(true);
    setError(null);
    try {
      await Promise.allSettled([
        apiRequest("/api/v1/google/gsc/sync", {
          method: "POST",
          body: JSON.stringify({ property_id: selectedId, days: 28, force_refresh: true }),
        }),
        apiRequest("/api/v1/google/ga4/sync", {
          method: "POST",
          body: JSON.stringify({ property_id: selectedId, days: 28, force_refresh: true }),
        }),
      ]);
      await loadCached(selectedId);
    } finally {
      setSyncing(false);
    }
  }

  return (
    <AppShell
      title="GSC & GA4 Telemetry Hub"
      subtitle="Search Analytics, Quick-Win queries (pos 4–10), AI Assistants traffic & audit correlation"
      primaryAction={
        selectedId ? (
          <PillButton onClick={() => void handleSync()} disabled={syncing}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>{syncing ? "Syncing..." : "Sync Google Data"}</span>
          </PillButton>
        ) : (
          <PillButton href="/settings/integrations">Connect Google</PillButton>
        )
      }
    >
      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          <SkeletonBlock className="h-36" />
          <SkeletonBlock className="h-36" />
        </div>
      ) : error ? (
        <GlassCard>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <p className="text-sm text-[var(--accent-coral)]">{error}</p>
            <PillButton href="/settings/integrations" variant="secondary">
              Manage Integrations
            </PillButton>
          </div>
        </GlassCard>
      ) : properties.length === 0 ? (
        <GlassCard>
          <div className="space-y-3">
            <StatusBadge tone="info" label="No Property Configured" />
            <p className="text-sm text-[var(--text-secondary)]">
              Add a property and connect Google Search Console &amp; GA4 to see live clicks,
              impressions, and AI assistant sessions.
            </p>
            <PillButton href="/properties/new">Add Property</PillButton>
          </div>
        </GlassCard>
      ) : (
        <div className="space-y-6">
          {(gscCaveat || ga4Caveat) ? (
            <GlassCard className="space-y-2">
              <StatusBadge tone="info" label="Telemetry Honesty Caveats" />
              {gscCaveat ? (
                <p className="text-xs text-[var(--text-secondary)]">{gscCaveat}</p>
              ) : null}
              {ga4Caveat ? (
                <p className="text-xs text-[var(--text-secondary)]">{ga4Caveat}</p>
              ) : null}
            </GlassCard>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <GlassCard>
              <div className="text-xs text-[var(--text-secondary)]">GSC Clicks (28d)</div>
              <div className="text-3xl font-bold tabular-nums pt-1">
                {formatMetric(gscTotals.clicks)}
              </div>
            </GlassCard>
            <GlassCard>
              <div className="text-xs text-[var(--text-secondary)]">GSC Impressions</div>
              <div className="text-3xl font-bold tabular-nums pt-1">
                {formatMetric(gscTotals.impressions)}
              </div>
            </GlassCard>
            <GlassCard variant="mint">
              <div className="text-xs font-semibold">GA4 AI Assistants Sessions</div>
              <div className="text-3xl font-bold tabular-nums pt-1">
                {formatMetric(ga4Channels["AI Assistants"]?.sessions ?? null)}
              </div>
            </GlassCard>
            <GlassCard>
              <div className="text-xs text-[var(--text-secondary)]">GA4 Organic Search</div>
              <div className="text-3xl font-bold tabular-nums pt-1">
                {formatMetric(ga4Channels["Organic Search"]?.sessions ?? null)}
              </div>
            </GlassCard>
          </div>

          <GlassCard className="space-y-3">
            <h2 className="text-lg font-semibold text-white">
              Quick-Win Queries (Positions 4.0–10.0)
            </h2>
            {quickWins.length === 0 ? (
              <p className="text-sm text-[var(--text-secondary)]">
                Connect Google Search Console and sync data to surface quick-win keywords.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-[var(--text-secondary)] border-b border-[var(--border-subtle)]">
                    <tr>
                      <th className="py-2 pr-4">Query</th>
                      <th className="py-2 pr-4">Pos</th>
                      <th className="py-2 pr-4">Impr</th>
                      <th className="py-2 pr-4">CTR</th>
                      <th className="py-2">Est. Upside</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {quickWins.map((q) => (
                      <tr key={`${q.query}-${q.page_url}`}>
                        <td className="py-2.5 pr-4 font-medium text-white">{q.query}</td>
                        <td className="py-2.5 pr-4 tabular-nums">{q.position}</td>
                        <td className="py-2.5 pr-4 tabular-nums">{q.impressions}</td>
                        <td className="py-2.5 pr-4 tabular-nums">
                          {(q.ctr * 100).toFixed(2)}%
                        </td>
                        <td className="py-2.5 tabular-nums text-[var(--accent-mint)]">
                          +{q.potential_extra_clicks} clicks
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </GlassCard>

          <GlassCard className="space-y-3">
            <h2 className="text-lg font-semibold text-white">
              Landing Page Traffic × 4-Pillar Score Correlation
            </h2>
            {correlation.length === 0 ? (
              <p className="text-sm text-[var(--text-secondary)]">
                Run an audit and sync GA4/GSC to correlate sessions with SEO, AEO, GEO &amp; WCAG scores.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-[var(--text-secondary)] border-b border-[var(--border-subtle)]">
                    <tr>
                      <th className="py-2 pr-4">Path</th>
                      <th className="py-2 pr-4">Sessions</th>
                      <th className="py-2 pr-4">AI Sessions</th>
                      <th className="py-2 pr-4">GSC Clicks</th>
                      <th className="py-2 pr-4">SEO</th>
                      <th className="py-2 pr-4">GEO</th>
                      <th className="py-2">WCAG</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {correlation.map((row) => (
                      <tr key={row.path}>
                        <td className="py-2.5 pr-4 font-mono text-xs text-white">{row.path}</td>
                        <td className="py-2.5 pr-4 tabular-nums">{row.ga4_sessions}</td>
                        <td className="py-2.5 pr-4 tabular-nums text-[var(--accent-mint)]">
                          {row.ga4_ai_sessions}
                        </td>
                        <td className="py-2.5 pr-4 tabular-nums">{row.gsc_clicks}</td>
                        <td className="py-2.5 pr-4 tabular-nums">{formatScore(row.seo_score)}</td>
                        <td className="py-2.5 pr-4 tabular-nums">{formatScore(row.geo_score)}</td>
                        <td className="py-2.5 tabular-nums">{formatScore(row.wcag_score)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </GlassCard>
        </div>
      )}
    </AppShell>
  );
}
