"use client";

import Link from "next/link";
import { PillButton } from "@/components/ui/PillButton";

interface LocalBusinessCardProps {
  business: {
    id: string;
    business_name: string;
    category: string | null;
    address: string | null;
    phone: string | null;
    rating: number | null;
    review_count: number;
    created_at: string;
  };
}

export function LocalBusinessCard({ business }: LocalBusinessCardProps) {
  return (
    <Link
      href={`/local-seo/${business.id}`}
      className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] hover:border-[var(--border-default)] transition-colors group"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1 min-w-[150px]">
          <h2 className="text-base font-semibold text-white group-hover:text-[var(--accent-lavender)] transition-colors">
            {business.business_name}
          </h2>
          {business.category ? (
            <p className="text-xs text-[var(--text-secondary)]">
              {business.category}
            </p>
          ) : null}
          <p className="text-xs text-[var(--text-muted)] truncate max-w-xs">
            {business.address ?? "No address"}
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-around gap-4 w-full md:w-auto">
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold">Rating:</span>
            <span>
              {business.rating ?? "—"} ({business.review_count} reviews)
            </span>
          </div>
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold">Phone:</span>
            <span>{business.phone ?? "—"}</span>
          </div>
        </div>
        <div className="flex items-end gap-2">
          <PillButton variant="secondary" className="px-3 py-2 text-xs">
            View Detail
          </PillButton>
        </div>
      </div>
    </Link>
  );
}
