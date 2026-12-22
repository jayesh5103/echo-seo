"use client";

import React, { useEffect, useState } from "react";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  LocalBusinessDto,
  LocalCitationDto,
  LocalRankingDto,
  NAPConsistencyDto,
  apiRequest,
} from "@/lib/api";
import { NAPConsistencyCard } from "@/components/NAPConsistencyCard";
import { CitationTable } from "@/components/CitationTable";
import { RankingTable } from "@/components/RankingTable";

export default function LocalSEODetailPage() {
  const businessId = window.location.pathname.split("/").pop() ?? "";
  const [business, setBusiness] = useState<LocalBusinessDto | null>(null);
  const [citations, setCitations] = useState<LocalCitationDto[]>([]);
  const [rankings, setRankings] = useState<LocalRankingDto[]>([]);
  const [nap, setNAP] = useState<NAPConsistencyDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!businessId) return;
      setLoading(true);
      try {
        const [bizRes, citRes, napRes, rankRes] = await Promise.all([
          apiRequest<LocalBusinessDto>(`/api/v1/local-seo/${businessId}`),
          apiRequest<LocalCitationDto[]>(
            `/api/v1/local-seo/${businessId}/citations`
          ),
          apiRequest<NAPConsistencyDto>(
            `/api/v1/local-seo/${businessId}/nap-consistency`
          ),
          apiRequest<LocalRankingDto[]>(
            `/api/v1/local-seo/${businessId}/rankings`
          ),
        ]);
        if (!active) return;
        setBusiness(bizRes);
        setCitations(citRes);
        setNAP(napRes);
        setRankings(rankRes);
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Local business not found.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [businessId]);

  useEffect(() => {
    const citationHandler = () => {
      void apiRequest<LocalCitationDto[]>(
        `/api/v1/local-seo/${businessId}/citations`
      ).then((data) => setCitations(data));
      void apiRequest<NAPConsistencyDto>(
        `/api/v1/local-seo/${businessId}/nap-consistency`
      ).then((data) => setNAP(data));
    };
    const rankingHandler = () => {
      void apiRequest<LocalRankingDto[]>(
        `/api/v1/local-seo/${businessId}/rankings`
      ).then((data) => setRankings(data));
    };
    window.addEventListener("citations-updated", citationHandler);
    window.addEventListener("rankings-updated", rankingHandler);
    return () => {
      window.removeEventListener("citations-updated", citationHandler);
      window.removeEventListener("rankings-updated", rankingHandler);
    };
  }, [businessId]);

  const handleRefresh = async () => {
    setLoading(true);
    try {
      const [bizRes, citRes, napRes, rankRes] = await Promise.all([
        apiRequest<LocalBusinessDto>(`/api/v1/local-seo/${businessId}`),
        apiRequest<LocalCitationDto[]>(
          `/api/v1/local-seo/${businessId}/citations`
        ),
        apiRequest<NAPConsistencyDto>(
          `/api/v1/local-seo/${businessId}/nap-consistency`
        ),
        apiRequest<LocalRankingDto[]>(
          `/api/v1/local-seo/${businessId}/rankings`
        ),
      ]);
      setBusiness(bizRes);
      setCitations(citRes);
      setNAP(napRes);
      setRankings(rankRes);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <AppShell title="Local Business" subtitle="Local SEO detail">
        <div className="space-y-4">
          <SkeletonBlock className="h-32" />
          <SkeletonBlock className="h-64" />
          <SkeletonBlock className="h-64" />
        </div>
      </AppShell>
    );
  }

  if (error || !business) {
    return (
      <AppShell title="Local Business" subtitle="Local SEO detail">
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">
            {error ?? "Local business not found."}
          </p>
          <PillButton href="/local-seo">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Local SEO</span>
          </PillButton>
        </GlassCard>
      </AppShell>
    );
  }

  return (
    <AppShell
      title={business.business_name}
      subtitle={business.category ?? "Local Business"}
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            variant="secondary"
            onClick={handleRefresh}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Refresh</span>
          </PillButton>
          <PillButton href="/local-seo" variant="ghost">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back</span>
          </PillButton>
        </div>
      }
    >
      <div className="space-y-6">
        {/* Business info card */}
        <GlassCard variant="elevated">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <StatusBadge
                  tone="pass"
                  label="Active"
                />
                <span className="text-xs text-[var(--text-secondary)]">
                  Local SEO tracking
                </span>
              </div>
              <p className="text-sm text-[var(--text-secondary)]">
                {business.address ?? "No address on file"}
              </p>
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                {business.phone ?? "No phone on file"} •{" "}
                {business.rating ?? "—"} ⭐ ({business.review_count} reviews)
              </p>
            </div>
            <div className="flex items-center gap-2">
              {business.google_business_profile_url ? (
                <a
                  href={business.google_business_profile_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-[var(--accent-lavender)] text-[var(--accent-lavender-text)] px-4 py-2 text-sm font-semibold hover:bg-[var(--accent-lavender-hover)]"
                >
                  <span className="h-4 w-4" aria-hidden="true">
                    <svg
                      fill="currentColor"
                      viewBox="0 0 24 24"
                      aria-hidden="true"
                    >
                      <path d="M21.97 4.97c-1.13-1.13-2.99-1.13-4.12 0L16 3.03c-.04.04-.07.09-.07.14v1.72c0 .28-.22.47-.47.47H5.48c-.26 0-.47-.2-.47-.47V4.97c0-.26-.21-.47-.47-.47C2.01 4.5 0 6.51 0 8.97v6.05c0 2.46 2.01 4.47 4.47 4.47h12.03c2.46 0 4.47-2.01 4.47-4.47V8.97c.01-2.46-2-4.47-4.46-4.47l-.02-.01zM5.48 13.05c-.26 0-.47-.2-.47-.47v-1.13c0-.26.21-.47.47-.47h7.63c.26 0 .47.2.47.47v1.13c0 .26-.21.47-.47.47zm4.47-5.48c-1.72 0-3.12 1.4-3.12 3.12s1.4 3.12 3.12 3.12 3.12-1.4 3.12-3.12-1.4-3.12-3.12-3.12z" />
                    </svg>
                  </span>
                  <span>View on Google</span>
                </a>
              ) : null}
            </div>
          </div>
        </GlassCard>

        {/* NAP Consistency */}
        <NAPConsistencyCard nap={nap ?? { total_citations: 0, consistent: 0, inconsistent: 0, missing: 0, consistency_pct: 0 }} />

        <div className="grid gap-4 md:grid-cols-4">
          <GlassCard className="md:col-span-4 lg:col-span-3">
            <CitationTable businessId={businessId} citations={citations} />
          </GlassCard>
          <GlassCard className="md:col-span-4 lg:col-span-3">
            <RankingTable businessId={businessId} rankings={rankings} />
          </GlassCard>
        </div>
      </div>
    </AppShell>
  );
}
