"use client";

import React from "react";

interface ChangeHistoryTableProps {
  changes: any[];
}

export function ChangeHistoryTable({ changes }: ChangeHistoryTableProps) {
  return (
    <div className="bg-[var(--surface-glass-2)] rounded-[var(--radius-card)] border border-[var(--border-subtle)] p-5">
      <h2 className="text-lg font-semibold text-white mb-4">Fix Kit Changes</h2>
      <table className="w-full text-left border-collapse">
        <thead>
          <tr className="border-b border-[var(--border-subtle)]">
            <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-left">File</th>
            <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-center">Target</th>
            <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-center">Status</th>
          </tr>
        </thead>
        <tbody>
          {changes.map((item) => (
              <tr key={item.id} className="border-b border-[var(--border-subtle)]">
                <td className="py-3 text-sm text-white">{item.filename}</td>
                <td className="py-3 text-sm text-[var(--text-secondary)] font-mono">{item.target_location}</td>
                <td className="py-3 text-sm text-center">
                  <span className="text-xs font-medium text-[var(--accent-lavender)]">
                    {item.ready_to_paste ? "Ready" : "To Confirm"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
