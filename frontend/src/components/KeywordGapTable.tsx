"use client";

import React, { useState } from "react";
import { Plus } from "lucide-react";
import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { GlassCard } from "@/components/ui/GlassCard";
import { apiRequest } from "@/lib/api";

interface KeywordGapTableProps {
  competitorId: string;
  gaps: Array<{
    id: string;
    keyword: string;
    competitor_position: number | null;
    our_position: number | null;
    status: string;
  }>;
}

export function KeywordGapTable({ competitorId, gaps }: KeywordGapTableProps) {
  const [newKeyword, setNewKeyword] = useState("");
  const [compPos, setCompPos] = useState("");
  const [ourPos, setOurPos] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAddGap(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await apiRequest(`/api/v1/competitors/${competitorId}/gaps`, {
        method: "POST",
        body: JSON.stringify({
          keyword: newKeyword.trim(),
          competitor_position: compPos ? parseInt(compPos, 10) : null,
          our_position: ourPos ? parseInt(ourPos, 10) : null,
          status: "identified",
        }),
      });
      setNewKeyword("");
      setCompPos("");
      setOurPos("");
      // Refresh by reloading the page data via parent
      window.dispatchEvent(new Event("competitor-gap-added"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add keyword gap.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <GlassCard className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold text-white">Keyword Opportunities</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Track keywords where your competitor ranks. Position data is
            manually entered — GSC only shows your own site&rsquo;s data.
          </p>
        </div>
        <PillButton
          onClick={() => document.getElementById("gap-keyword")?.focus()}
          variant="secondary"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          <span>Add Gap</span>
        </PillButton>
      </div>

      {error ? (
        <StatusBadge tone="critical" label={error} />
      ) : null}

      <form onSubmit={handleAddGap} className="grid gap-3 md:grid-cols-4 items-end">
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Keyword
          </label>
          <input
            id="gap-keyword"
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. running shoes"
            value={newKeyword}
            onChange={(e) => setNewKeyword(e.target.value)}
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
            placeholder="e.g. 12"
            value={ourPos}
            onChange={(e) => setOurPos(e.target.value)}
          />
        </div>
        <div className="col-span-2 md:col-span-1">
          <PillButton
            type="submit"
            disabled={loading}
            className="w-full"
          >
            {loading ? "Adding..." : "Add Gap"}
          </PillButton>
        </div>
      </form>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-[var(--border-subtle)]">
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                Keyword
              </th>
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-center">
                Their Position
              </th>
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-center">
                Our Position
              </th>
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                Status
              </th>
            </tr>
          </thead>
          <tbody>
            {gaps.length === 0 ? (
              <tr>
                <td colSpan={4} className="py-8 text-center text-[var(--text-muted)]">
                  No keyword gaps tracked yet. Add your first opportunity above.
                </td>
              </tr>
            ) : (
              gaps.map((gap) => (
                <tr
                  key={gap.id}
                  className="border-b border-[var(--border-subtle)] hover:bg-white/5 transition-colors"
                >
                  <td className="py-3 text-sm text-white">
                    {gap.keyword}
                  </td>
                  <td className="py-3 text-sm text-center">
                    {gap.competitor_position ?? (
                      <span className="text-[var(--text-muted)]">—</span>
                    )}
                  </td>
                  <td className="py-3 text-sm text-center">
                    {gap.our_position ?? (
                      <span className="text-[var(--text-muted)]">—</span>
                    )}
                  </td>
                  <td className="py-3 text-sm">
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
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </GlassCard>
  );
}
