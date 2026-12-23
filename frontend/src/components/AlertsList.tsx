"use client";

import { PillButton } from "@/components/ui/PillButton";
import { GlassCard } from "@/components/ui/GlassCard";
import { apiRequest } from "@/lib/api";
import { AlertItem } from "@/components/AlertItem";

interface AlertsListProps {
  alerts: {
    id: string;
    alert_type: string;
    severity: string;
    title: string;
    message: string;
    is_read: boolean;
    created_at: string;
    read_at: string | null;
  }[];
  unreadCount: number;
  onRefresh: () => void;
}

export function AlertsList({ alerts, unreadCount, onRefresh }: AlertsListProps) {
  const markAllRead = async () => {
    await apiRequest("/api/v1/monitoring/alerts/mark-all-read", {
      method: "POST",
    });
    onRefresh();
  };

  return (
    <GlassCard className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold text-white">Alerts</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            {unreadCount} unread
          </p>
        </div>
        <div className="flex items-center gap-2">
          {unreadCount > 0 ? (
            <PillButton variant="secondary" onClick={markAllRead} className="px-3 py-1.5 text-xs">
              Mark All Read
            </PillButton>
          ) : null}
          <PillButton variant="secondary" onClick={onRefresh} className="px-3 py-1.5 text-xs">
            Refresh
          </PillButton>
        </div>
      </div>

      {alerts.length === 0 ? (
        <p className="py-6 text-sm text-[var(--text-secondary)] text-center">
          No alerts. Everything looks good!
        </p>
      ) : (
        <div className="space-y-3">
          {alerts.map((a) => (
            <AlertItem
              key={a.id}
              alert={a}
              onMarkRead={() => {
                void apiRequest<{ unread_count: number }>(
                  "/api/v1/monitoring/alerts/unread-count"
                ).then(() => onRefresh());
              }}
            />
          ))}
        </div>
      )}
    </GlassCard>
  );
}
