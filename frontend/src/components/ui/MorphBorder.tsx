"use client";

import React from "react";

interface MorphBorderProps {
  children: React.ReactNode;
  className?: string;
  animate?: boolean;
  color?: "lavender" | "mint" | "gold" | "coral";
}

const COLOR_MAP: Record<string, string> = {
  lavender: "var(--accent-lavender)",
  mint: "var(--accent-mint)",
  gold: "var(--accent-gold)",
  coral: "var(--accent-coral)",
};

export function MorphBorder({
  children,
  className = "",
  animate = true,
  color = "lavender",
}: MorphBorderProps) {
  return (
    <div
      className={`relative rounded-[var(--radius-card)] border border-[${COLOR_MAP[color]}]/40 ${className}`}
    >
      <div
        className={`absolute inset-0 rounded-[var(--radius-card)] border border-[${COLOR_MAP[color]}]/60 blur-[8px] opacity-50 ${animate ? "animate-pulse" : "static"}`}
        aria-hidden="true"
      />
      <div className="relative rounded-[var(--radius-card)] border border-white/5 p-[1px]">
        <div className="relative rounded-[var(--radius-card)] bg-[var(--surface-glass-2)] p-5 backdrop-blur-lg text-[var(--text-primary)]">
          {children}
        </div>
      </div>
    </div>
  );
}
