"use client";

import React, { useState } from "react";
import { PillButton } from "@/components/ui/PillButton";
import { GlassCard } from "@/components/ui/GlassCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";

interface AddCompetitorFormProps {
  onAdd: () => void;
}

export function AddCompetitorForm({ onAdd }: AddCompetitorFormProps) {
  const [name, setName] = useState("");
  const [domain, setDomain] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await apiRequest("/api/v1/competitors", {
        method: "POST",
        body: JSON.stringify({ name, domain }),
      });
      setName("");
      setDomain("");
      onAdd();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to add competitor."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <GlassCard className="space-y-4">
      <h2 className="text-lg font-semibold text-white">Track a Competitor</h2>
      <p className="text-xs text-[var(--text-secondary)]">
        Enter a competitor&rsquo;s domain to compare SEO, accessibility, and AI
        visibility scores over time.
      </p>
      <form onSubmit={handleSubmit} className="grid gap-3 md:grid-cols-4 items-end">
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Name
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. Example Store"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Domain
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. example.com"
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
          />
        </div>
        <div className="col-span-2 md:col-span-1">
          <PillButton
            type="submit"
            disabled={loading}
            className="w-full"
          >
            {loading ? "Adding..." : "Add Competitor"}
          </PillButton>
        </div>
      </form>
      {error ? (
        <StatusBadge tone="critical" label={error} />
      ) : null}
    </GlassCard>
  );
}
