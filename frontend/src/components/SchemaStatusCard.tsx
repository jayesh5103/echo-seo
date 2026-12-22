"use client";

import { StatusBadge } from "@/components/ui/StatusBadge";

interface SchemaStatusCardProps {
  invalidCount: number;
  totalCount: number;
}

export function SchemaStatusCard({ invalidCount, totalCount }: SchemaStatusCardProps) {
  const validCount = totalCount - invalidCount;
  const pct = totalCount > 0 ? Math.round((validCount / totalCount) * 100) : 0;
  const tone = pct >= 80 ? "pass" : pct >= 50 ? "warn" : "critical";

  return (
    <div className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] space-y-4">
      <div className="flex items-center justify-between">
        <div className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            Schema Markup Coverage
          </p>
          <h2 className="text-2xl font-bold text-white">{pct}%</h2>
        </div>
        <StatusBadge tone={tone} label={`${validCount}/${totalCount} valid`} />
      </div>
      {invalidCount > 0 ? (
        <p className="text-sm text-[var(--text-secondary)]">
          {invalidCount} product(s) missing valid JSON-LD schema. Fix to enable
          rich results in search.
        </p>
      ) : (
        <p className="text-sm text-[var(--accent-mint)]">
          All products have valid schema markup.
        </p>
      )}
    </div>
  );
}
