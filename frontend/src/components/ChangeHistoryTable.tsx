"use client";

import React from "react";
import { FixKitItemDto, ProductChangeDto } from "@/lib/api";

export type ChangeHistoryEntry = FixKitItemDto | ProductChangeDto;

interface ChangeHistoryTableProps {
  changes: ChangeHistoryEntry[];
}

export function ChangeHistoryTable({ changes }: ChangeHistoryTableProps) {
  return (
    <div className="bg-[var(--surface-glass-2)] rounded-[var(--radius-card)] border border-[var(--border-subtle)] p-5">
      <h2 className="text-lg font-semibold text-white mb-4">Change History</h2>
      <table className="w-full text-left border-collapse">
        <thead>
          <tr className="border-b border-[var(--border-subtle)]">
            <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-left">Item</th>
            <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-center">Details</th>
            <th className="pb-2 text-xs font-semibold text-[var(--text-muted)] text-center">Status / Date</th>
          </tr>
        </thead>
        <tbody>
          {changes.map((item) => {
            if ("field" in item) {
              return (
                <tr key={item.id} className="border-b border-[var(--border-subtle)]">
                  <td className="py-3 text-sm text-white">{item.field}</td>
                  <td className="py-3 text-sm text-[var(--text-secondary)] font-mono">
                    {item.old_value ?? "—"} → {item.new_value ?? "—"}
                  </td>
                  <td className="py-3 text-sm text-center text-xs text-[var(--text-muted)]">
                    {new Date(item.detected_at).toLocaleDateString()}
                  </td>
                </tr>
              );
            }
            return (
              <tr key={item.id} className="border-b border-[var(--border-subtle)]">
                <td className="py-3 text-sm text-white">{item.filename}</td>
                <td className="py-3 text-sm text-[var(--text-secondary)] font-mono">{item.target_location}</td>
                <td className="py-3 text-sm text-center">
                  <span className="text-xs font-medium text-[var(--accent-lavender)]">
                    {item.ready_to_paste ? "Ready" : "To Confirm"}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
