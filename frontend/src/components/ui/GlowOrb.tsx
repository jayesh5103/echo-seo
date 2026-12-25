"use client";

import React from "react";

interface GlowOrbProps {
  color?: "lavender" | "mint" | "gold" | "coral";
  size?: "sm" | "md" | "lg" | "xl";
  x?: string;
  y?: string;
  opacity?: string;
  animate?: boolean;
}

const COLOR_MAP: Record<string, string> = {
  lavender: "var(--accent-lavender)",
  mint: "var(--accent-mint)",
  gold: "var(--accent-gold)",
  coral: "var(--accent-coral)",
};

const SIZE_MAP: Record<string, string> = {
  sm: "h-32 w-32",
  md: "h-48 w-48",
  lg: "h-64 w-64",
  xl: "h-80 w-80",
};

const OPACITY_MAP: Record<string, string> = {
  lavender: "bg-[var(--accent-lavender)]/20",
  mint: "bg-[var(--accent-mint)]/20",
  gold: "bg-[var(--accent-gold)]/20",
  coral: "bg-[var(--accent-coral)]/20",
};

export function GlowOrb({
  color = "lavender",
  size = "lg",
  x = "0",
  y = "0",
  opacity = "20",
  animate = true,
}: GlowOrbProps) {
  return (
    <div
      className={`absolute rounded-full blur-[128px] ${COLOR_MAP[color]}/20 ${SIZE_MAP[size]} ${animate ? "animate-pulse" : ""}`}
      style={{
        left: x,
        top: y,
        opacity: opacity === "20" ? undefined : parseFloat(opacity) / 100,
      }}
      aria-hidden="true"
    />
  );
}
