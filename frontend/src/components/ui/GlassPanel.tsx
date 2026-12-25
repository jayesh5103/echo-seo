"use client";

import React from "react";

interface GlassCardProps {
  children: React.ReactNode;
  variant?: "glass" | "mint" | "elevated" | "elevated-mint";
  className?: string;
  p?: string;
}

export function GlassCard({
  children,
  variant = "glass",
  className = "",
  p = "p-5",
}: GlassCardProps) {
  const variantClasses: Record<string, string> = {
    glass: "bg-[var(--surface-glass-2)] text-[var(--text-primary)] border-[var(--border-subtle)]",
    mint: "bg-[var(--accent-mint)] text-[var(--accent-mint-text)] border-transparent",
    elevated: "bg-[var(--surface-glass-3)] text-[var(--text-primary)] border-[var(--border-default)]",
    "elevated-mint": "bg-[var(--surface-glass-3)] bg-[var(--accent-mint)]/10 text-[var(--text-primary)] border-[var(--border-default)]",
  };

  return (
    <div
      className={`rounded-[var(--radius-card)] border p-5 backdrop-blur-lg ${variantClasses[variant] || variantClasses.glass} ${className} ${p ? `p-${p}` : ""}`}
    >
      {children}
    </div>
  );
}

export function GlassPanel({
  children,
  variant = "glass",
  className = "",
  p = "p-5",
}: GlassCardProps) {
  const variantClasses: Record<string, string> = {
    glass: "bg-[var(--surface-glass-2)] text-[var(--text-primary)] border-[var(--border-subtle)]",
    mint: "bg-[var(--accent-mint)] text-[var(--accent-mint-text)] border-transparent",
    elevated: "bg-[var(--surface-glass-3)] text-[var(--text-primary)] border-[var(--border-default)]",
    "elevated-mint": "bg-[var(--surface-glass-3)] bg-[var(--accent-mint)]/10 text-[var(--text-primary)] border-[var(--border-default)]",
  };

  return (
    <div
      className={`rounded-[var(--radius-card)] border p-5 backdrop-blur-lg ${variantClasses[variant] || variantClasses.glass} ${className} ${p ? `p-${p}` : ""}`}
    >
      {children}
    </div>
  );
}
