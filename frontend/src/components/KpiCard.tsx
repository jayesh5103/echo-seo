import React from "react";

interface KpiCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  trend?: "up" | "down" | "neutral";
  trendValue?: string;
}

export function KpiCard({
  label,
  value,
  sublabel,
  trend,
  trendValue,
}: KpiCardProps) {
  const trendClasses = {
    up: "text-[var(--accent-mint)]",
    down: "text-[var(--accent-coral)]",
    neutral: "text-[var(--text-secondary)]",
  };
  const trendIcons = {
    up: "↑",
    down: "↓",
    neutral: "→",
  };

  return (
    <div className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] space-y-2">
      <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
        {label}
      </p>
      <div className="text-2xl font-bold tabular-nums text-white">
        {value}
      </div>
      {sublabel ? (
        <p className="text-xs text-[var(--text-secondary)]">{sublabel}</p>
      ) : null}
      {trend && trendValue ? (
        <div className="flex items-center gap-1">
          <span className={`text-xs font-medium ${trendClasses[trend]}`}>
            {trendIcons[trend]} {trendValue}
          </span>
        </div>
      ) : null}
    </div>
  );
}
