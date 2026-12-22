"use client";

import React, { useState } from "react";
import { PillButton } from "@/components/ui/PillButton";
import { GlassCard } from "@/components/ui/GlassCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";

interface AddProductFormProps {
  onAdd: () => void;
}

export function AddProductForm({ onAdd }: AddProductFormProps) {
  const [propertyId, setPropertyId] = useState("");
  const [url, setUrl] = useState("");
  const [sku, setSku] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const body: Record<string, string> = {
        property_id: propertyId.trim(),
        url: url.trim(),
      };
      if (sku) body.sku = sku.trim();

      await apiRequest("/api/v1/ecommerce", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setPropertyId("");
      setUrl("");
      setSku("");
      onAdd();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add product.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <GlassCard className="space-y-4">
      <h2 className="text-lg font-semibold text-white">Add Product</h2>
      <p className="text-xs text-[var(--text-secondary)]">
        Track product pages for JSON-LD schema, price, and stock changes.
      </p>
      {error ? (
        <StatusBadge tone="critical" label={error} />
      ) : null}
      <form onSubmit={handleSubmit} className="grid gap-3 md:grid-cols-4 items-end">
        <div className="space-y-1 md:col-span-2">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Property ID
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000"
            value={propertyId}
            onChange={(e) => setPropertyId(e.target.value)}
          />
        </div>
        <div className="space-y-1 md:col-span-2">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            Product URL
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. https://store.com/product/shoes"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[var(--text-secondary)]">
            SKU (optional)
          </label>
          <input
            className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)]"
            placeholder="e.g. SKU-12345"
            value={sku}
            onChange={(e) => setSku(e.target.value)}
          />
        </div>
        <div className="col-span-2 md:col-span-1">
          <PillButton type="submit" disabled={loading} className="w-full">
            {loading ? "Adding..." : "Add Product"}
          </PillButton>
        </div>
      </form>
    </GlassCard>
  );
}
