import React from "react";
import Link from "next/link";

type ButtonVariant = "primary" | "secondary" | "ghost";

interface PillButtonProps {
  children: React.ReactNode;
  variant?: ButtonVariant;
  href?: string;
  type?: "button" | "submit" | "reset";
  disabled?: boolean;
  onClick?: () => void;
  className?: string;
  ariaLabel?: string;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-[var(--accent-lavender)] text-[var(--accent-lavender-text)] font-semibold hover:bg-[var(--accent-lavender-hover)] border border-transparent",
  secondary:
    "bg-white/5 text-[var(--text-primary)] font-medium border border-[var(--border-default)] hover:bg-white/10",
  ghost:
    "bg-transparent text-[var(--text-secondary)] font-medium border border-transparent hover:text-[var(--text-primary)] hover:bg-white/5",
};

export function PillButton({
  children,
  variant = "primary",
  href,
  type = "button",
  disabled = false,
  onClick,
  className = "",
  ariaLabel,
}: PillButtonProps) {
  const base =
    "inline-flex min-h-[44px] min-w-[44px] items-center justify-center gap-2 rounded-full px-5 text-sm transition-colors disabled:opacity-50 disabled:cursor-not-allowed";
  const classes = `${base} ${VARIANT_CLASSES[variant]} ${className}`;

  if (href) {
    return (
      <Link href={href} className={classes} aria-label={ariaLabel}>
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
