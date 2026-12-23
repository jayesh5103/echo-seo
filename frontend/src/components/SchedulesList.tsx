"use client";

import React, { useState } from "react";
import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { GlassCard } from "@/components/ui/GlassCard";
import { apiRequest } from "@/lib/api";
import { ScheduleItem } from "@/components/ScheduleItem";

interface ScheduleFormProps {
  onAdd: () => void;
}

export function ScheduleForm({ onAdd }: ScheduleFormProps) {
  const [propertyId, setPropertyId] = useState("");
  const [frequency, setFrequency] = useState("weekly");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await apiRequest("/api/v1/monitoring/schedules", {
        method: "POST",
        body: JSON.stringify({ property_id: propertyId.trim(), frequency }),
      });
      setPropertyId("");
      onAdd();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add schedule.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <GlassCard className="space-y-4">
      <h2 className="text-lg font-semibold text-white">Add Scheduled Audit</h2>
      <p className="text-xs text-[var(--text-secondary)]">
        Schedule recurring audits for a property.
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
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Frequency
          </label>
          <select
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            value={frequency}
            onChange={(e) => setFrequency(e.target.value)}
          >
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
          </select>
        </div>
        <div className="col-span-2 md:col-span-1">
          <PillButton type="submit" disabled={loading} className="w-full">
            {loading ? "Adding..." : "Add Schedule"}
          </PillButton>
        </div>
      </form>
    </GlassCard>
  );
}

interface SchedulesListProps {
  schedules: {
    id: string;
    property_id: string;
    property_name: string | null;
    frequency: string;
    enabled: boolean;
    last_run: string | null;
    next_run: string | null;
  }[];
  onRefresh: () => void;
}

export function SchedulesList({ schedules, onRefresh }: SchedulesListProps) {
  return (
    <GlassCard className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold text-white">Scheduled Audits</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            {schedules.length} scheduled
          </p>
        </div>
        <PillButton variant="secondary" onClick={onRefresh} className="px-3 py-1.5 text-xs">
          Refresh
        </PillButton>
      </div>

      {schedules.length === 0 ? (
        <p className="py-6 text-sm text-[var(--text-secondary)] text-center">
          No scheduled audits. Add one below to automate monitoring.
        </p>
      ) : (
        <div className="space-y-3">
          {schedules.map((s) => (
            <ScheduleItem key={s.id} schedule={s} onRefresh={onRefresh} />
          ))}
        </div>
      )}
    </GlassCard>
  );
}
