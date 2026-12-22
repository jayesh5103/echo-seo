"use client";

import Link from "next/link";
import { PillButton } from "@/components/ui/PillButton";

interface ContentGapCardProps {
  gap: {
    id: string;
    keyword: string;
    competitor_name: string | null;
    competitor_position: number | null;
    our_position: number | null;
    search_volume: number | null;
    keyword_difficulty: number | null;
    status: string;
    content_draft_id: string | null;
  };
}

export function ContentGapCard({ gap }: ContentGapCardProps) {
  return (
    <Link
      href={`/content-gaps/${gap.id}`}
      className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] hover:border-[var(--border-default)] transition-colors group"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1 min-w-[160px]">
          <h2 className="text-base font-semibold text-white group-hover:text-[var(--accent-lavender)] transition-colors">
            {gap.keyword}
          </h2>
          {gap.competitor_name ? (
            <p className="text-xs text-[var(--text-secondary)]">
              Competitor: {gap.competitor_name}
            </p>
          ) : null}
          <p className="text-xs text-[var(--text-muted)]">
            Status: {gap.status.replace("_", " ")}
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-around gap-4 w-full md:w-auto">
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold">Their pos:</span>
            <span>{gap.competitor_position ?? "—"}</span>
          </div>
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold">Our pos:</span>
            <span>{gap.our_position ?? "—"}</span>
          </div>
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold">Vol:</span>
            <span>{gap.search_volume ?? "—"}</span>
          </div>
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
