"use client";

import React, { useState } from "react";
import { PillButton } from "@/components/ui/PillButton";
import { GlassCard } from "@/components/ui/GlassCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";

interface GenerateBriefFromGapFormProps {
  gapId: string;
  onBriefGenerated: () => void;
}

type BriefResponse = {
  brief: Record<string, unknown>;
  draft_id: string;
  gap_id: string;
  target_keyword: string;
};

export function GenerateBriefFromGapForm({
  gapId,
  onBriefGenerated,
}: GenerateBriefFromGapFormProps) {
  const [propertyId, setPropertyId] = useState("");
  const [title, setTitle] = useState("");
  const [authorName, setAuthorName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [brief, setBrief] = useState<Record<string, unknown> | null>(null);
  const [draftId, setDraftId] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = (await apiRequest<BriefResponse>(
        `/api/v1/content-gaps/${gapId}/brief`,
        {
          method: "POST",
          body: JSON.stringify({
            property_id: propertyId,
            title: title || undefined,
            author_name: authorName || undefined,
          }),
        }
      )) as BriefResponse;
      setBrief(res.brief);
      setDraftId(res.draft_id);
      onBriefGenerated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate brief.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <GlassCard className="space-y-4">
      <h2 className="text-lg font-semibold text-white">Generate Content Brief</h2>
      <p className="text-xs text-[var(--text-secondary)]">
        Create an AEO/SEO content brief for this keyword using Blog Studio.
      </p>
      {error ? (
        <StatusBadge tone="critical" label={error} />
      ) : null}
      <form onSubmit={handleSubmit} className="grid gap-3 md:grid-cols-4 items-end">
        <div className="space-y-1 md:col-span-2">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Property ID
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000"
            value={propertyId}
            onChange={(e) => setPropertyId(e.target.value)}
          />
        </div>
        <div className="space-y-1 md:col-span-2">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Brief Title (optional)
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. How to Choose Running Shoes"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </div>
        <div className="space-y-1 md:col-span-2">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Author Name (optional)
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. Jane Doe"
            value={authorName}
            onChange={(e) => setAuthorName(e.target.value)}
          />
        </div>
        <div className="col-span-2 md:col-span-1">
          <PillButton type="submit" disabled={loading} className="w-full">
            {loading ? "Generating..." : "Generate Brief"}
          </PillButton>
        </div>
      </form>

      {brief ? (
        <div className="pt-4 border-t border-[var(--border-subtle)]">
          <h3 className="text-sm font-semibold text-[var(--accent-mint)] mb-2">
            Brief Generated
          </h3>
          <p className="text-xs text-[var(--text-secondary)] mb-2">
            Draft ID: {draftId}
          </p>
          <pre className="overflow-x-auto rounded-[var(--radius-inner)] bg-black/40 p-3 text-xs text-[var(--accent-mint)] font-mono max-h-64">
            {JSON.stringify(brief, null, 2)}
          </pre>
        </div>
      ) : null}
    </GlassCard>
  );
}
