"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Plus, Play, ArrowRight } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { ScoreRing } from "@/components/ui/ScoreRing";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  ApiError,
  AuditRunDto,
  PropertyDto,
  apiRequest,
  formatScore,
} from "@/lib/api";

export default function WorkspacePage() {
  const router = useRouter();
  const [properties, setProperties] = useState<PropertyDto[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [audits, setAudits] = useState<AuditRunDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [launching, setLaunching] = useState(false);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const props = await apiRequest<PropertyDto[]>("/api/v1/properties");
        if (!active) return;
        setProperties(props);
        if (props.length > 0) {
          const firstId = props[0].id;
          setSelectedId(firstId);
          const runs = await apiRequest<AuditRunDto[]>(
            `/api/v1/audits?property_id=${firstId}`
          );
          if (active) setAudits(runs);
        }
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setError("Sign in to access your tracked websites, blogs, and audit history.");
        } else {
          setError(err instanceof Error ? err.message : "Failed to load workspace.");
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

  async function selectProperty(id: string) {
    setSelectedId(id);
    try {
      const runs = await apiRequest<AuditRunDto[]>(
        `/api/v1/audits?property_id=${id}`
      );
      setAudits(runs);
    } catch {
      // keep existing state
    }
  }

  async function handleQuickAudit() {
    if (!selectedId) return;
    setLaunching(true);
    try {
      const run = await apiRequest<AuditRunDto>("/api/v1/audits", {
        method: "POST",
        body: JSON.stringify({
          property_id: selectedId,
          audit_scope: "full",
          max_pages: 20,
        }),
      });
      router.push(`/audits/${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to start audit");
      setLaunching(false);
    }
  }

  const latestAudit = audits.find((a) => a.status === "completed") ?? audits[0] ?? null;

  return (
    <AppShell
      title="Command Center"
      subtitle="Unified health across Classic SEO, AEO, GEO, and WCAG 2.2 accessibility"
      primaryAction={
        selectedId ? (
          <PillButton onClick={handleQuickAudit} disabled={launching}>
            <Play className="h-4 w-4" aria-hidden="true" />
            <span>{launching ? "Starting..." : "Run New Audit"}</span>
          </PillButton>
        ) : (
          <PillButton href="/properties/new">
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span>Add Property</span>
          </PillButton>
        )
      }
    >
      {loading ? (
        <div className="grid gap-4 md:grid-cols-3">
          <SkeletonBlock className="h-40" />
          <SkeletonBlock className="h-40" />
          <SkeletonBlock className="h-40" />
        </div>
      ) : error ? (
        <GlassCard>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <StatusBadge tone="warn" label="Authentication Required" />
              <p className="text-sm text-[var(--text-secondary)] pt-1">{error}</p>
            </div>
            <PillButton href="/auth/login">Sign In</PillButton>
          </div>
        </GlassCard>
      ) : properties.length === 0 ? (
        <GlassCard>
          <div className="flex flex-col items-start gap-4 py-4">
            <StatusBadge tone="info" label="No Properties Yet" />
            <h2 className="text-xl font-semibold text-white">
              Add your first website, blog, or store
            </h2>
            <p className="max-w-xl text-sm text-[var(--text-secondary)]">
              EchoSEO crawls up to 500 internal pages via SSRF-guarded HTTP &amp; Chromium,
              scores all 4 pillars, and pairs findings with GSC &amp; GA4 telemetry.
            </p>
            <PillButton href="/properties/new">
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Add First Property</span>
            </PillButton>
          </div>
        </GlassCard>
      ) : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Properties">
              {properties.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  role="tab"
                  aria-selected={p.id === selectedId}
                  onClick={() => void selectProperty(p.id)}
                  className={`min-h-[44px] rounded-full px-4 text-sm font-medium transition-colors border ${
                    p.id === selectedId
                      ? "bg-white/10 text-white border-[var(--border-default)]"
                      : "border-transparent text-[var(--text-secondary)] hover:text-white hover:bg-white/5"
                  }`}
                >
                  {p.name}
                </button>
              ))}
            </div>
            <PillButton href="/properties/new" variant="secondary">
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>New Property</span>
            </PillButton>
          </div>

          <div className="grid gap-4 lg:grid-cols-12">
            <GlassCard variant="mint" className="lg:col-span-4 flex flex-col justify-between gap-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider">
                  Overall Health
                </span>
                <StatusBadge
                  tone={
                    latestAudit?.status === "completed"
                      ? "pass"
                      : latestAudit?.status === "blocked_by_waf"
                        ? "critical"
                        : "info"
                  }
                  label={latestAudit ? latestAudit.status.toUpperCase() : "NOT AUDITED"}
                />
              </div>
              <div className="text-5xl font-bold tabular-nums">
                {formatScore(latestAudit?.health_score)}
              </div>
              <p className="text-xs font-medium">
                {latestAudit
                  ? `${latestAudit.pages_crawled} pages audited · ${latestAudit.target_url}`
                  : "Run your first 4-pillar audit to generate scores and Fix Kit."}
              </p>
            </GlassCard>

            <GlassCard className="lg:col-span-8 flex flex-wrap items-center justify-around gap-6">
              <ScoreRing label="Classic SEO" score={latestAudit?.seo_score} />
              <ScoreRing label="AEO Answers" score={latestAudit?.aeo_score} />
              <ScoreRing label="GEO & Bots" score={latestAudit?.geo_score} />
              <ScoreRing label="WCAG 2.2" score={latestAudit?.wcag_score} />
            </GlassCard>
          </div>

          <GlassCard>
            <div className="flex items-center justify-between pb-4 border-b border-[var(--border-subtle)]">
              <h2 className="text-lg font-semibold text-white">Recent Audit Runs</h2>
              <span className="text-xs text-[var(--text-secondary)]">
                {audits.length} recorded
              </span>
            </div>
            {audits.length === 0 ? (
              <p className="py-6 text-sm text-[var(--text-secondary)]">
                No audit runs yet for this property. Use &ldquo;Run New Audit&rdquo; above.
              </p>
            ) : (
              <div className="divide-y divide-[var(--border-subtle)]">
                {audits.map((run) => (
                  <div
                    key={run.id}
                    className="flex flex-wrap items-center justify-between gap-4 py-3.5"
                  >
                    <div className="space-y-0.5">
                      <div className="text-sm font-medium text-white">{run.target_url}</div>
                      <div className="text-xs text-[var(--text-secondary)]">
                        Scope: {run.audit_scope} · Pages: {run.pages_crawled} · Status:{" "}
                        {run.status}
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      <span className="text-sm font-bold tabular-nums text-[var(--accent-mint)]">
                        {formatScore(run.health_score)} / 100
                      </span>
                      <Link
                        href={`/audits/${run.id}`}
                        className="inline-flex min-h-[44px] items-center gap-1 text-sm font-medium text-[var(--accent-lavender)] hover:underline"
                      >
                        <span>Inspect</span>
                        <ArrowRight className="h-4 w-4" aria-hidden="true" />
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </GlassCard>
        </div>
      )}
    </AppShell>
  );
}
