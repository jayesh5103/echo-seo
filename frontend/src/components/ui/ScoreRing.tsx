import React from "react";
import { formatScore } from "@/lib/api";

interface ScoreRingProps {
  label: string;
  score: number | null | undefined;
  size?: number;
}

export function ScoreRing({ label, score, size = 84 }: ScoreRingProps) {
  const radius = (size - 10) / 2;
  const circumference = 2 * Math.PI * radius;
  const numeric =
    score !== null && score !== undefined && !Number.isNaN(score)
      ? Math.max(0, Math.min(100, score))
      : null;
  const offset =
    numeric !== null
      ? circumference - (numeric / 100) * circumference
      : circumference;

  const strokeColor =
    numeric === null
      ? "var(--text-muted)"
      : numeric >= 85
        ? "var(--accent-mint)"
        : numeric >= 65
          ? "var(--accent-gold)"
          : "var(--accent-coral)";

  return (
    <div
      className="flex flex-col items-center gap-2"
      aria-label={`${label}: ${formatScore(score)} out of 100`}
    >
      <div className="relative flex items-center justify-center" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90" aria-hidden="true">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="rgba(255,255,255,0.1)"
            strokeWidth={6}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={strokeColor}
            strokeWidth={6}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
          />
        </svg>
        <span className="absolute text-lg font-bold tabular-nums text-[var(--text-primary)]">
          {formatScore(score)}
        </span>
      </div>
      <span className="text-xs font-medium text-[var(--text-secondary)]">
        {label}
      </span>
    </div>
  );
}
