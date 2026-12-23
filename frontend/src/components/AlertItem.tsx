"use client";

import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";

interface AlertItemProps {
  alert: {
    id: string;
    alert_type: string;
    severity: string;
    title: string;
    message: string;
    is_read: boolean;
    created_at: string;
    read_at: string | null;
  };
  onMarkRead: () => void;
}

const severityTone = (sev: string) => {
  if (sev === "critical") return "critical";
  if (sev === "high") return "warn";
  if (sev === "medium") return "warn";
  return "info";
};

export function AlertItem({ alert, onMarkRead }: AlertItemProps) {
  const markRead = async () => {
    await apiRequest(`/api/v1/monitoring/alerts/${alert.id}/read`, {
      method: "PATCH",
    });
    onMarkRead();
  };

  return (
    <div
      className={`rounded-[var(--radius-card)] border p-4 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] ${
        alert.is_read ? "bg-white/5" : "bg-white/10 border-[var(--border-focus)]"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <StatusBadge tone={severityTone(alert.severity)} label={alert.severity} />
          <span
            className={`text-xs font-semibold ${
              alert.is_read ? "text-[var(--text-muted)]" : "text-[var(--accent-lavender)]"
            }`}
          >
            {alert.alert_type.replace("_", " ")}
          </span>
        </div>
        <span className="text-xs text-[var(--text-muted)]">
          {new Date(alert.created_at).toLocaleDateString()}
        </span>
      </div>
      <h3 className="text-sm font-semibold text-white mt-2">{alert.title}</h3>
      <p className="text-xs text-[var(--text-secondary)] mt-1">{alert.message}</p>
      {!alert.is_read ? (
        <PillButton
          variant="secondary"
          onClick={markRead}
          className="mt-3 px-3 py-1.5 text-xs"
        >
          Mark as Read
        </PillButton>
      ) : null}
    </div>
  );
}
