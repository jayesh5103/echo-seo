import React from "react";

interface GlassCardProps {
  children: React.ReactNode;
  variant?: "glass" | "mint" | "elevated";
  className?: string;
}

export function GlassCard({
  children,
  variant = "glass",
  className = "",
}: GlassCardProps) {
  const variantClasses =
    variant === "mint"
      ? "bg-[var(--accent-mint)] text-[var(--accent-mint-text)] border-transparent"
      : variant === "elevated"
        ? "bg-[var(--surface-glass-3)] text-[var(--text-primary)] border-[var(--border-default)]"
        : "bg-[var(--surface-glass-2)] text-[var(--text-primary)] border-[var(--border-subtle)]";

  return (
    <div
      className={`rounded-[var(--radius-card)] border p-5 backdrop-blur-lg transition-colors ${variantClasses} ${className}`}
    >
      {children}
    </div>
  );
}
