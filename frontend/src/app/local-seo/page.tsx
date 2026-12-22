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
  LocalBusinessDto,
  apiRequest,
} from "@/lib/api";
import { AddLocalBusinessForm } from "@/components/AddLocalBusinessForm";
import { LocalBusinessCard } from "@/components/LocalBusinessCard";

export default function LocalSEOPage() {
  const [businesses, setBusinesses] = useState<LocalBusinessDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest<LocalBusinessDto[]>("/api/v1/local-seo");
        if (!active) return;
        setBusinesses(data);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setError("Sign in to access local SEO tracking.");
        } else {
          setError(
            err instanceof Error ? err.message : "Failed to load local businesses."
          );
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
      void apiRequest<LocalBusinessDto[]>("/api/v1/local-seo").then((data) => {
        setBusinesses(data);
      });
    };
    window.addEventListener("local-business-added", handler);
    return () => window.removeEventListener("local-business-added", handler);
  }, []);

  async function handleRefresh() {
    setLoading(true);
    try {
      const data = await apiRequest<LocalBusinessDto[]>("/api/v1/local-seo");
      setBusinesses(data);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <AppShell title="Local SEO" subtitle="Local business tracking & NAP consistency">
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
      <AppShell title="Local SEO" subtitle="Local business tracking & NAP consistency">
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
      title="Local SEO"
      subtitle="Track local business profiles, NAP consistency & local pack rankings"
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
        {businesses.length === 0 ? (
          <GlassCard>
            <div className="flex flex-col items-center gap-4 py-8 text-center">
              <StatusBadge tone="info" label="No Local Businesses Yet" />
              <h2 className="text-xl font-semibold text-white">
                Add your first local business
              </h2>
              <p className="max-w-xl text-sm text-[var(--text-secondary)]">
                Track your Google Business Profile, directory citations, and
                local pack rankings to improve local search visibility.
              </p>
            </div>
          </GlassCard>
        ) : null}

        <div className="grid gap-4 md:grid-cols-3">
          {businesses.map((b) => (
            <LocalBusinessCard key={b.id} business={b} />
          ))}
        </div>

        <GlassCard>
          <AddLocalBusinessForm onAdd={() => {
            void apiRequest<LocalBusinessDto[]>("/api/v1/local-seo").then((data) => {
              setBusinesses(data);
            });
          }} />
        </GlassCard>
      </div>
    </AppShell>
  );
}
