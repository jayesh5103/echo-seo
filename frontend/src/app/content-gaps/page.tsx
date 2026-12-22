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
  ContentGapDto,
  apiRequest,
} from "@/lib/api";
import { AddContentGapForm } from "@/components/AddContentGapForm";
import { ContentGapCard } from "@/components/ContentGapCard";

export default function ContentGapsPage() {
  const [gaps, setGaps] = useState<ContentGapDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest<ContentGapDto[]>("/api/v1/content-gaps");
        if (!active) return;
        setGaps(data);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setError("Sign in to access content gaps.");
        } else {
          setError(err instanceof Error ? err.message : "Failed to load content gaps.");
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

  useEffect(() => {
    const handler = () => {
      void apiRequest<ContentGapDto[]>("/api/v1/content-gaps").then((data) => {
        setGaps(data);
      });
    };
    window.addEventListener("content-gap-added", handler);
    return () => window.removeEventListener("content-gap-added", handler);
  }, []);

  async function handleRefresh() {
    setLoading(true);
    try {
      const data = await apiRequest<ContentGapDto[]>("/api/v1/content-gaps");
      setGaps(data);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <AppShell title="Content Gaps" subtitle="Keyword opportunities vs. competitors">
        <div className="grid gap-4 md:grid-cols-3">
          <SkeletonBlock className="h-56" />
          <SkeletonBlock className="h-56" />
          <SkeletonBlock className="h-56" />
        </div>
      </AppShell>
    );
  }

  if (error) {
    return (
      <AppShell title="Content Gaps" subtitle="Keyword opportunities vs. competitors">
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

  return (
    <AppShell
      title="Content Gaps"
      subtitle="Find keywords your competitors rank for but you don't"
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            onClick={handleRefresh}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Refresh</span>
          </PillButton>
          <PillButton href="/competitors" variant="secondary">
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
            <span>Import from Competitor</span>
          </PillButton>
        </div>
      }
    >
      <div className="space-y-6">
        {gaps.length === 0 ? (
          <GlassCard>
            <div className="flex flex-col items-center gap-4 py-8 text-center">
              <StatusBadge tone="info" label="No Content Gaps Yet" />
              <h2 className="text-xl font-semibold text-white">
                Add your first content gap
              </h2>
              <p className="max-w-xl text-sm text-[var(--text-secondary)]">
                Track keywords where competitors rank and you don&rsquo;t. Turn
                each gap into a Blog Studio brief with one click.
              </p>
            </div>
          </GlassCard>
        ) : null}

        <div className="grid gap-4 md:grid-cols-3">
          {gaps.map((g) => (
            <ContentGapCard key={g.id} gap={g} />
          ))}
        </div>

        <GlassCard>
          <AddContentGapForm onAdd={() => {
            void apiRequest<ContentGapDto[]>("/api/v1/content-gaps").then((data) => {
              setGaps(data);
            });
          }} />
        </GlassCard>
      </div>
    </AppShell>
  );
}
