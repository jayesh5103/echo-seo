"use client";

interface ChangeHistoryTableProps {
  changes: {
    id: string;
    field: string;
    old_value: string | null;
    new_value: string | null;
    detected_at: string;
  }[];
}

export function ChangeHistoryTable({ changes }: ChangeHistoryTableProps) {
  return (
    <div className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)]">
      <h2 className="text-lg font-semibold text-white mb-4">Change History</h2>
      {changes.length === 0 ? (
        <p className="py-6 text-sm text-[var(--text-secondary)] text-center">
          No changes detected yet. Run a schema check to start monitoring.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[var(--border-subtle)]">
                <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                  Field
                </th>
                <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                  Old Value
                </th>
                <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                  New Value
                </th>
                <th className="pb-2 text-xs font-semibold text-[var(--text-muted)]">
                  Detected
                </th>
              </tr>
            </thead>
            <tbody>
              {changes.map((c) => (
                <tr
                  key={c.id}
                  className="border-b border-[var(--border-subtle)] hover:bg-white/5 transition-colors"
                >
                  <td className="py-3 text-sm text-white">
                    {c.field.replace("_", " ")}
                  </td>
                  <td className="py-3 text-sm text-white/70 truncate max-w-xs">
                    {c.old_value ?? "—"}
                  </td>
                  <td className="py-3 text-sm text-white truncate max-w-xs">
                    {c.new_value ?? "—"}
                  </td>
                  <td className="py-3 text-sm text-[var(--text-muted)] font-mono">
                    {new Date(c.detected_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
