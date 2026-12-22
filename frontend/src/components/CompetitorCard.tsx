"use client";

import Link from "next/link";
import { PillButton } from "@/components/ui/PillButton";
import { ScoreRing } from "@/components/ui/ScoreRing";

interface CompetitorCardProps {
  competitor: {
    id: string;
    name: string;
    domain: string;
    created_at: string;
    latest_snapshot: {
      seo_score: number | null;
      wcag_score: number | null;
      geo_score: number | null;
      title: string | null;
      h1: string | null;
      word_count: number;
      has_schema: boolean;
      captured_at: string | null;
    } | null;
  };
}

export function CompetitorCard({ competitor }: CompetitorCardProps) {
  const snap = competitor.latest_snapshot;

  return (
    <Link
      href={`/competitors/${competitor.id}`}
      className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] hover:border-[var(--border-default)] transition-colors group"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1 min-w-[150px]">
          <h2 className="text-base font-semibold text-white group-hover:text-[var(--accent-lavender)] transition-colors">
            {competitor.name}
          </h2>
          <p className="text-xs text-[var(--text-secondary)] truncate">
            {competitor.domain}
          </p>
          {snap?.captured_at ? (
            <p className="text-xs text-[var(--text-muted)]">
              Last checked: {new Date(snap.captured_at).toLocaleDateString()}
            </p>
          ) : (
            <p className="text-xs text-[var(--text-muted)]">
              Not crawled yet
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center justify-around gap-4 w-full md:w-auto">
          <ScoreRing label="SEO" score={snap?.seo_score ?? null} size={56} />
          <ScoreRing label="WCAG" score={snap?.wcag_score ?? null} size={56} />
          <ScoreRing label="GEO" score={snap?.geo_score ?? null} size={56} />
        </div>
        <div className="flex items-end gap-2">
          <PillButton variant="secondary" className="px-3 py-2 text-xs">
            View Detail
          </PillButton>
        </div>
      </div>
    </Link>
  );
}
