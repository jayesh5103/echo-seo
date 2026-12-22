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
  CompetitorDto,
  apiRequest,
} from "@/lib/api";
import { AddCompetitorForm } from "@/components/AddCompetitorForm";
import { CompetitorCard } from "@/components/CompetitorCard";

export default function CompetitorsPage() {
  const [competitors, setCompetitors] = useState<CompetitorDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest<CompetitorDto[]>("/api/v1/competitors");
        if (!active) return;
        setCompetitors(data);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setError("Sign in to access competitor tracking.");
        } else {
          setError(err instanceof Error ? err.message : "Failed to load competitors.");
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

  // Refresh when a new gap is added from child pages via event listener
  useEffect(() => {
    const handler = () => {
      void apiRequest<CompetitorDto[]>("/api/v1/competitors").then((data) => {
        setCompetitors(data);
      });
    };
    window.addEventListener("competitor-gap-added", handler);
    return () => window.removeEventListener("competitor-gap-added", handler);
  }, []);

  async function handleRefresh() {
    setLoading(true);
    try {
      const data = await apiRequest<CompetitorDto[]>("/api/v1/competitors");
      setCompetitors(data);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <AppShell title="Competitors" subtitle="Compare against your rivals">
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
      <AppShell title="Competitors" subtitle="Compare against your rivals">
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
      title="Competitors"
      subtitle="See how you stack up against your rivals"
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            onClick={handleRefresh}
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
      <div className="space-y-6">
        {competitors.length === 0 ? (
          <GlassCard>
            <div className="flex flex-col items-center gap-4 py-8 text-center">
              <StatusBadge tone="info" label="No Competitors Yet" />
              <h2 className="text-xl font-semibold text-white">
                Add your first competitor
              </h2>
              <p className="max-w-xl text-sm text-[var(--text-secondary)]">
                Track competitor domains to compare SEO, WCAG accessibility, and
                AI visibility scores over time. Spot keyword opportunities and
                see where you stand.
              </p>
            </div>
          </GlassCard>
        ) : null}

        <div className="grid gap-4 md:grid-cols-3">
          {competitors.map((c) => (
            <CompetitorCard key={c.id} competitor={c} />
          ))}
        </div>

        <GlassCard>
          <AddCompetitorForm onAdd={() => {
            void apiRequest<CompetitorDto[]>("/api/v1/competitors").then((data) => {
              setCompetitors(data);
            });
          }} />
        </GlassCard>
      </div>
    </AppShell>
  );
}
