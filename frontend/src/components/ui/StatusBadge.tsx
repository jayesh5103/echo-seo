import React from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Info } from "lucide-react";

export type BadgeTone = "pass" | "warn" | "critical" | "info";

interface StatusBadgeProps {
  tone: BadgeTone;
  label: string;
}

const TONE_MAP: Record<
  BadgeTone,
  { classes: string; Icon: React.ComponentType<{ className?: string }> }
> = {
  pass: {
    classes:
      "bg-[var(--accent-mint)] text-[var(--accent-mint-text)]",
    Icon: CheckCircle2,
  },
  warn: {
    classes:
      "bg-[var(--accent-gold)] text-[var(--accent-gold-text)]",
    Icon: AlertTriangle,
  },
  critical: {
    classes:
      "bg-[var(--accent-coral)]/20 text-[var(--accent-coral)] border border-[var(--accent-coral)]/40",
    Icon: AlertCircle,
  },
  info: {
    classes:
      "bg-[var(--accent-lavender)]/20 text-[var(--accent-lavender)] border border-[var(--accent-lavender)]/35",
    Icon: Info,
  },
};

export function StatusBadge({ tone, label }: StatusBadgeProps) {
  const { classes, Icon } = TONE_MAP[tone];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold tracking-wide ${classes}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
