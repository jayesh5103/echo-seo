"use client";

interface NAPConsistencyCardProps {
  nap: {
    total_citations: number;
    consistent: number;
    inconsistent: number;
    missing: number;
    consistency_pct: number;
  };
}

export function NAPConsistencyCard({ nap }: NAPConsistencyCardProps) {
  const pctColor =
    nap.consistency_pct >= 80
      ? "text-[var(--accent-mint)]"
      : nap.consistency_pct >= 50
        ? "text-[var(--accent-gold)]"
        : "text-[var(--accent-coral)]";

  return (
    <div className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] space-y-4">
      <h2 className="text-lg font-semibold text-white">NAP Consistency</h2>
      <div className={`text-4xl font-bold tabular-nums ${pctColor}`}>
        {nap.consistency_pct}%
      </div>
      <p className="text-xs text-[var(--text-secondary)]">
        {nap.consistent} of {nap.total_citations} listings consistent
      </p>
      <div className="grid gap-2 text-sm">
        <div className="flex items-center justify-between gap-4 p-2 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
          <span className="text-xs text-[var(--text-secondary)]">Consistent</span>
          <span className="font-mono text-[var(--accent-mint)]">
            {nap.consistent}
          </span>
        </div>
        <div className="flex items-center justify-between gap-4 p-2 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
          <span className="text-xs text-[var(--text-secondary)]">Inconsistent</span>
          <span className="font-mono text-[var(--accent-gold)]">
            {nap.inconsistent}
          </span>
        </div>
        <div className="flex items-center justify-between gap-4 p-2 rounded-[var(--radius-inner)] bg-white/5 border border-[var(--border-subtle)]">
          <span className="text-xs text-[var(--text-secondary)]">Missing</span>
          <span className="font-mono text-[var(--accent-coral)]">
            {nap.missing}
          </span>
        </div>
      </div>
    </div>
  );
}
