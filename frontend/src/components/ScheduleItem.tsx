"use client";

import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";

interface ScheduleItemProps {
  schedule: {
    id: string;
    property_id: string;
    property_name: string | null;
    frequency: string;
    enabled: boolean;
    last_run: string | null;
    next_run: string | null;
  };
  onRefresh: () => void;
}

export function ScheduleItem({ schedule, onRefresh }: ScheduleItemProps) {
  const toggleEnabled = async () => {
    await apiRequest(`/api/v1/monitoring/schedules/${schedule.id}`, {
      method: "PATCH",
      body: JSON.stringify({ enabled: !schedule.enabled }),
    });
    onRefresh();
  };

  return (
    <div className="rounded-[var(--radius-card)] border p-4 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold text-white">
            {schedule.property_name ?? "Property"}
          </h3>
          <span className="text-xs text-[var(--text-muted)]">
            {schedule.frequency}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge
            tone={schedule.enabled ? "pass" : "info"}
            label={schedule.enabled ? "Enabled" : "Disabled"}
          />
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-secondary)] mt-2">
        <span>
          Last run:{ " " }
          {schedule.last_run ? new Date(schedule.last_run).toLocaleDateString() : "—"}
        </span>
        <span>
          Next run:{ " " }
          {schedule.next_run ? new Date(schedule.next_run).toLocaleDateString() : "—"}
        </span>
      </div>
      <PillButton
        variant="secondary"
        onClick={toggleEnabled}
        className="mt-3 px-3 py-1.5 text-xs w-full"
      >
        {schedule.enabled ? "Disable" : "Enable"}
      </PillButton>
    </div>
  );
}
