import React from "react";

interface SkeletonBlockProps {
  className?: string;
}

export function SkeletonBlock({ className = "h-24 w-full" }: SkeletonBlockProps) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse rounded-[var(--radius-card)] bg-white/[0.06] border border-[var(--border-subtle)] ${className}`}
    />
  );
}
