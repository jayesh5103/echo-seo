"use client";

import React, { useState } from "react";
import { PillButton } from "@/components/ui/PillButton";
import { GlassCard } from "@/components/ui/GlassCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";

interface AddContentGapFormProps {
  competitorId?: string;
  onAdd: () => void;
}

export function AddContentGapForm({
  competitorId,
  onAdd,
}: AddContentGapFormProps) {
  const [keyword, setKeyword] = useState("");
  const [compPos, setCompPos] = useState("");
  const [ourPos, setOurPos] = useState("");
  const [searchVol, setSearchVol] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const body: Record<string, string | number> = { keyword: keyword.trim() };
      if (competitorId) body.competitor_id = competitorId;
      if (compPos) body.competitor_position = parseInt(compPos, 10);
      if (ourPos) body.our_position = parseInt(ourPos, 10);
      if (searchVol) body.search_volume = parseInt(searchVol, 10);
      if (difficulty) body.keyword_difficulty = parseInt(difficulty, 10);

      await apiRequest("/api/v1/content-gaps", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setKeyword("");
      setCompPos("");
      setOurPos("");
      setSearchVol("");
      setDifficulty("");
      onAdd();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add content gap.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <GlassCard className="space-y-4">
      <h2 className="text-lg font-semibold text-white">Add Content Gap</h2>
      <p className="text-xs text-[var(--text-secondary)]">
        Track a keyword where a competitor ranks but you don&rsquo;t. Position
        data is entered manually — GSC only shows your own site&rsquo;s data.
      </p>
      {error ? (
        <StatusBadge tone="critical" label={error} />
      ) : null}
      <form onSubmit={handleSubmit} className="grid gap-3 md:grid-cols-4 items-end">
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Keyword
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. running shoes"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Their Position
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. 3"
            value={compPos}
            onChange={(e) => setCompPos(e.target.value)}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Our Position
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. —"
            value={ourPos}
            onChange={(e) => setOurPos(e.target.value)}
          />
        </div>
        <div className="col-span-2 md:col-span-1">
          <PillButton type="submit" disabled={loading} className="w-full">
            {loading ? "Adding..." : "Add Gap"}
          </PillButton>
        </div>
      </form>
    </GlassCard>
  );
}
