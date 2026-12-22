"use client";

import React, { useState } from "react";
import { Plus } from "lucide-react";
import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { GlassCard } from "@/components/ui/GlassCard";
import { apiRequest } from "@/lib/api";

interface CitationTableProps {
  businessId: string;
  citations: {
    id: string;
    directory: string;
    url: string | null;
    business_name_on_listing: string | null;
    address_on_listing: string | null;
    phone_on_listing: string | null;
    status: string;
    notes: string | null;
  }[];
}

export function CitationTable({ businessId, citations }: CitationTableProps) {
  const [newDir, setNewDir] = useState("");
  const [newStatus, setNewStatus] = useState("consistent");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAddCitation(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await apiRequest(`/api/v1/local-seo/${businessId}/citations`, {
        method: "POST",
        body: JSON.stringify({
          directory: newDir.trim(),
          status: newStatus,
        }),
      });
      setNewDir("");
      setNewStatus("consistent");
      // Refresh citations via event
      window.dispatchEvent(new Event("citations-updated"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add citation.");
    } finally {
      setLoading(false);
    }
  }

  const citationTone = (status: string) => {
    if (status === "consistent") return "pass";
    if (status === "inconsistent") return "warn";
    return "info";
  };

  return (
    <GlassCard className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold text-white">Directory Citations</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Track NAP consistency across directories
          </p>
        </div>
        <PillButton
          onClick={() => document.getElementById("citation-directory")?.focus()}
          variant="secondary"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          <span>Add Citation</span>
        </PillButton>
      </div>

      {error ? (
        <StatusBadge tone="critical" label={error} />
      ) : null}

      <form onSubmit={handleAddCitation} className="grid gap-3 md:grid-cols-4 items-end">
        <div className="space-y-1 md:col-span-2">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Directory
          </label>
          <input
            id="citation-directory"
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. Yelp"
            value={newDir}
            onChange={(e) => setNewDir(e.target.value)}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Status
          </label>
          <select
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            value={newStatus}
            onChange={(e) => setNewStatus(e.target.value)}
          >
            <option value="consistent">Consistent</option>
            <option value="inconsistent">Inconsistent</option>
            <option value="missing">Missing</option>
          </select>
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
                Directory
              </th>
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                Status
              </th>
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                Business Name
              </th>
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                Address
              </th>
              <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                Phone
              </th>
            </tr>
          </thead>
          <tbody>
            {citations.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-[var(--text-muted)]">
                  No citations tracked yet. Add your first directory listing.
                </td>
              </tr>
            ) : (
              citations.map((c) => (
                <tr
                  key={c.id}
                  className="border-b border-[var(--border-subtle)] hover:bg-white/5 transition-colors"
                >
                  <td className="py-3 text-sm text-white">{c.directory}</td>
                  <td className="py-3 text-sm">
                    <StatusBadge
                      tone={citationTone(c.status)}
                      label={c.status}
                    />
                  </td>
                  <td className="py-3 text-sm text-white/90 truncate max-w-xs">
                    {c.business_name_on_listing ?? "—"}
                  </td>
                  <td className="py-3 text-sm text-white/90 truncate max-w-xs">
                    {c.address_on_listing ?? "—"}
                  </td>
                  <td className="py-3 text-sm text-white/90 truncate max-w-xs">
                    {c.phone_on_listing ?? "—"}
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
