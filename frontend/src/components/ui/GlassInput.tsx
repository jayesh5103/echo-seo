"use client";

import React from "react";

interface GlassInputProps {
  id?: string;
  label?: string;
  type?: string;
  value?: string;
  placeholder?: string;
  onChange?: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onBlur?: (e: React.FocusEvent<HTMLInputElement>) => void;
  onFocus?: (e: React.FocusEvent<HTMLInputElement>) => void;
  error?: string;
  required?: boolean;
  className?: string;
}

export function GlassInput({
  id,
  label,
  type = "text",
  value,
  placeholder,
  onChange,
  onBlur,
  onFocus,
  error,
  required,
  className = "",
}: GlassInputProps) {
  return (
    <div className="space-y-2">
      {label && (
        <label
          htmlFor={id}
          className="block text-xs font-semibold text-[var(--text-secondary)] mb-1"
        >
          {label}{required ? " *" : ""}
        </label>
      )}
      <input
        id={id}
        type={type}
        placeholder={placeholder}
        value={value}
        onChange={onChange}
        onBlur={onBlur}
        onFocus={onFocus}
        required={required}
        className={`w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)] transition-colors ${error ? "border-[var(--accent-coral)]" : ""} ${className}`}
      />
      {error && (
        <p className="text-xs text-[var(--accent-coral)] mt-1">{error}</p>
      )}
    </div>
  );
}
