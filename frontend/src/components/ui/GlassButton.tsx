"use client";

import React from "react";
import Link from "next/link";

type ButtonVariant =
  | "primary"
  | "secondary"
  | "ghost"
  | "danger"
  | "success";

interface GlassButtonProps {
  children: React.ReactNode;
  variant?: ButtonVariant;
  href?: string;
  type?: "button" | "submit" | "reset";
  disabled?: boolean;
  onClick?: () => void;
  className?: string;
  ariaLabel?: string;
  size?: "sm" | "md" | "lg";
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-[var(--accent-lavender)] text-[var(--accent-lavender-text)] hover:bg-[var(--accent-lavender-hover)] border border-transparent",
  secondary:
    "bg-white/5 text-[var(--text-primary)] border border-[var(--border-default)] hover:bg-white/10",
  ghost:
    "bg-transparent text-[var(--text-secondary)] border border-transparent hover:text-[var(--text-primary)] hover:bg-white/5",
  danger:
    "bg-[var(--accent-coral)]/20 text-[var(--accent-coral)] border border-[var(--accent-coral)]/40 hover:bg-[var(--accent-coral)]/30",
  success:
    "bg-[var(--accent-mint)] text-[var(--accent-mint-text)] hover:bg-[var(--accent-mint)] border border-transparent",
};

const SIZE_CLASSES: Record<string, string> = {
  sm: "px-3 py-1.5 text-xs",
  md: "px-4 py-2 text-sm",
  lg: "px-6 py-3 text-base",
};

export function GlassButton({
  children,
  variant = "secondary",
  href,
  type = "button",
  disabled = false,
  onClick,
  className = "",
  ariaLabel,
  size = "md",
}: GlassButtonProps) {
  const base =
    "inline-flex items-center justify-center gap-2 rounded-full font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed min-h-[44px]";

  const classes = `${base} ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`;

  if (href) {
    return (
      <Link
        href={href}
        className={classes}
        onClick={onClick}
        aria-label={ariaLabel}
      >
        {children}
      </Link>
    );
  }

  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      aria-label={ariaLabel}
      className={classes}
    >
      {children}
    </button>
  );
}
