"use client";

import React, { useState } from "react";
import { Plus } from "lucide-react";
import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { GlassCard } from "@/components/ui/GlassCard";
import { apiRequest } from "@/lib/api";

interface RankingTableProps {
  businessId: string;
  rankings: {
    id: string;
    keyword: string;
    map_pack_position: number | null;
    organic_position: number | null;
  }[];
}

export function RankingTable({ businessId, rankings }: RankingTableProps) {
  const [newKeyword, setNewKeyword] = useState("");
  const [newMapPos, setNewMapPos] = useState("");
  const [newOrgPos, setNewOrgPos] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAddRanking(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const body: Record<string, string | number> = {
        keyword: newKeyword.trim(),
      };
      if (newMapPos) body.map_pack_position = parseInt(newMapPos, 10);
      if (newOrgPos) body.organic_position = parseInt(newOrgPos, 10);

      await apiRequest(`/api/v1/local-seo/${businessId}/rankings`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setNewKeyword("");
      setNewMapPos("");
      setNewOrgPos("");
      window.dispatchEvent(new Event("rankings-updated"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add ranking.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <GlassCard className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold text-white">Local Rankings</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Track local pack positions for target keywords
          </p>
        </div>
        <PillButton
          onClick={() => document.getElementById("ranking-keyword")?.focus()}
          variant="secondary"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          <span>Add Ranking</span>
        </PillButton>
      </div>

      {error ? (
        <StatusBadge tone="critical" label={error} />
      ) : null}

      <form onSubmit={handleAddRanking} className="grid gap-3 md:grid-cols-4 items-end">
        <div className="space-y-1 md:col-span-2">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Keyword
          </label>
          <input
            id="ranking-keyword"
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. plumber near me"
            value={newKeyword}
            onChange={(e) => setNewKeyword(e.target.value)}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Map Pack Position
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. 3"
            value={newMapPos}
            onChange={(e) => setNewMapPos(e.target.value)}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Organic Position
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. 8"
            value={newOrgPos}
            onChange={(e) => setNewOrgPos(e.target.value)}
          />
        </div>
        <div className="col-span-2 md:col-span-1">
          <PillButton type="submit" disabled={loading} className="w-full">
            {loading ? "Adding..." : "Add"}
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
                Map Pack
              </th>
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-center">
                Organic
              </th>
            </tr>
          </thead>
          <tbody>
            {rankings.length === 0 ? (
              <tr>
                <td colSpan={3} className="py-8 text-center text-[var(--text-muted)]">
                  No rankings tracked yet. Add your first keyword.
                </td>
              </tr>
            ) : (
              rankings.map((r) => (
                <tr
                  key={r.id}
                  className="border-b border-[var(--border-subtle)] hover:bg-white/5 transition-colors"
                >
                  <td className="py-3 text-sm text-white">{r.keyword}</td>
                  <td className="py-3 text-sm text-center font-mono text-white/90">
                    {r.map_pack_position ?? "—"}
                  </td>
                  <td className="py-3 text-sm text-center font-mono text-white/90">
                    {r.organic_position ?? "—"}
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
