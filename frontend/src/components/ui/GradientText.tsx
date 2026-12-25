"use client";

import React from "react";

interface GradientTextProps {
  children: React.ReactNode;
  className?: string;
  gradient?: "lavender-mint" | "mint-gold" | "gold-coral" | "full-spectrum";
}

const GRADIENT_MAP: Record<string, string> = {
  "lavender-mint": "from-[var(--accent-lavender)] via-[var(--accent-mint)] to-[var(--accent-gold)]",
  "mint-gold": "from-[var(--accent-mint)] via-[var(--accent-gold)] to-[var(--accent-coral)]",
  "gold-coral": "from-[var(--accent-gold)] via-[var(--accent-coral)] to-[var(--accent-lavender)]",
  "full-spectrum": "from-[var(--accent-lavender)] via-[var(--accent-mint)] via-[var(--accent-gold)] via-[var(--accent-coral)] to-[var(--accent-lavender)]",
};

export function GradientText({
  children,
  className = "",
  gradient = "lavender-mint",
}: GradientTextProps) {
  return (
    <span
      className={`bg-gradient-to-r ${GRADIENT_MAP[gradient] || GRADIENT_MAP["lavender-mint"]} bg-clip-text text-transparent ${className}`}
    >
      {children}
    </span>
  );
}
