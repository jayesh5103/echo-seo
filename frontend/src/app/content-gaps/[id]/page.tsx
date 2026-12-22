"use client";

import React, { useEffect, useState } from "react";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  ContentGapDto,
  apiRequest,
} from "@/lib/api";
import { GenerateBriefFromGapForm } from "@/components/GenerateBriefFromGapForm";

export default function ContentGapDetailPage() {
  const gapId = window.location.pathname.split("/").pop() ?? "";
  const [gap, setGap] = useState<ContentGapDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!gapId) return;
      setLoading(true);
      try {
        const data = await apiRequest<ContentGapDto>(
          `/api/v1/content-gaps/${gapId}`
        );
        if (!active) return;
        setGap(data);
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Content gap not found.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [gapId]);

  useEffect(() => {
    const handler = () => {
      void apiRequest<ContentGapDto>(`/api/v1/content-gaps/${gapId}`).then((data) => {
        setGap(data);
      });
    };
    window.addEventListener("content-gap-added", handler);
    return () => window.removeEventListener("content-gap-added", handler);
  }, [gapId]);

  const handleRefresh = async () => {
    setLoading(true);
    try {
      const data = await apiRequest<ContentGapDto>(
        `/api/v1/content-gaps/${gapId}`
      );
      setGap(data);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  };

  const handleStatusChange = async (newStatus: string) => {
    if (!gap) return;
    try {
      const updated = await apiRequest<ContentGapDto>(
        `/api/v1/content-gaps/${gapId}`,
        {
          method: "PATCH",
          body: JSON.stringify({ status: newStatus }),
        }
      );
      setGap(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update status.");
    }
  };

  if (loading) {
    return (
      <AppShell title="Content Gap" subtitle="Keyword opportunity detail">
        <div className="space-y-4">
          <SkeletonBlock className="h-32" />
          <SkeletonBlock className="h-64" />
        </div>
      </AppShell>
    );
  }

  if (error || !gap) {
    return (
      <AppShell title="Content Gap" subtitle="Keyword opportunity detail">
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">
            {error ?? "Content gap not found."}
          </p>
          <PillButton href="/content-gaps">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Content Gaps</span>
          </PillButton>
        </GlassCard>
      </AppShell>
    );
  }

  return (
    <AppShell
      title={gap.keyword}
      subtitle={gap.competitor_name ?? "Manual keyword gap"}
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            variant="secondary"
            onClick={handleRefresh}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Refresh</span>
          </PillButton>
          <PillButton href="/content-gaps" variant="ghost">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back</span>
          </PillButton>
        </div>
      }
    >
      <div className="space-y-6">
        {/* Gap details */}
        <GlassCard variant="elevated">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="space-y-1">
                <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Keyword
                </p>
                <h2 className="text-2xl font-bold text-white">{gap.keyword}</h2>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge
                  tone={
                    gap.status === "published"
                      ? "pass"
                      : gap.status === "in_progress"
                        ? "warn"
                        : "info"
                  }
                  label={gap.status.replace("_", " ").replace(/\b\w/g, (l) => l.toUpperCase())}
                />
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-4">
              <div className="p-3 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
                <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Competitor Position
                </p>
                <p className="text-xl font-mono text-[var(--accent-mint)]">
                  {gap.competitor_position ?? "—"}
                </p>
              </div>
              <div className="p-3 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
                <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Our Position
                </p>
                <p className="text-xl font-mono text-[var(--accent-mint)]">
                  {gap.our_position ?? "—"}
                </p>
              </div>
              <div className="p-3 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
                <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Search Volume
                </p>
                <p className="text-xl font-mono text-[var(--accent-mint)]">
                  {gap.search_volume ?? "—"}
                </p>
              </div>
              <div className="p-3 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
                <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Keyword Difficulty
                </p>
                <p className="text-xl font-mono text-[var(--accent-mint)]">
                  {gap.keyword_difficulty ?? "—"}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap gap-4 pt-4 border-t border-[var(--border-subtle)]">
              <div className="flex items-center gap-2 text-sm">
                <span className="font-semibold text-[var(--text-secondary)]">
                  Status:
                </span>
                <button
                  onClick={() => handleStatusChange("identified")}
                  className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
                    gap.status === "identified"
                      ? "bg-[var(--accent-lavender)] text-[var(--accent-lavender-text)]"
                      : "bg-white/5 text-[var(--text-secondary)] hover:bg-white/10"
                  }`}
                >
                  Identified
                </button>
                <button
                  onClick={() => handleStatusChange("in_progress")}
                  className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
                    gap.status === "in_progress"
                      ? "bg-[var(--accent-gold)] text-[var(--accent-gold-text)]"
                      : "bg-white/5 text-[var(--text-secondary)] hover:bg-white/10"
                  }`}
                >
                  In Progress
                </button>
                <button
                  onClick={() => handleStatusChange("published")}
                  className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
                    gap.status === "published"
                      ? "bg-[var(--accent-mint)] text-[var(--accent-mint-text)]"
                      : "bg-white/5 text-[var(--text-secondary)] hover:bg-white/10"
                  }`}
                >
                  Published
                </button>
              </div>
              {gap.content_draft_id && (
                <div className="flex items-center gap-2 text-sm">
                  <span className="font-semibold text-[var(--text-secondary)]">
                    Draft:
                  </span>
                  <span className="text-xs text-[var(--accent-mint)] font-mono">
                    {gap.content_draft_id}
                  </span>
                </div>
              )}
            </div>
          </div>
        </GlassCard>

        {/* Brief generation */}
        <GlassCard>
          <GenerateBriefFromGapForm
            gapId={gap.id}
            onBriefGenerated={() => {
              void apiRequest<ContentGapDto>(
                `/api/v1/content-gaps/${gapId}`
              ).then((data) => setGap(data));
            }}
          />
        </GlassCard>
      </div>
    </AppShell>
  );
}
