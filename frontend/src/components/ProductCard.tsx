"use client";

import Link from "next/link";
import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";

interface ProductCardProps {
  product: {
    id: string;
    url: string;
    sku: string | null;
    title: string | null;
    price: string | null;
    stock_status: string | null;
    schema_valid: boolean;
    last_checked: string;
  };
}

export function ProductCard({ product }: ProductCardProps) {
  return (
    <Link
      href={`/ecommerce/${product.id}`}
      className="rounded-[var(--radius-card)] border p-5 backdrop-blur-lg border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] hover:border-[var(--border-default)] transition-colors group"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1 min-w-[150px]">
          <h2 className="text-base font-semibold text-white group-hover:text-[var(--accent-lavender)] transition-colors truncate">
            {product.title ?? product.url}
          </h2>
          {product.sku ? (
            <p className="text-xs text-[var(--text-secondary)]">SKU: {product.sku}</p>
          ) : null}
          <p className="text-xs text-[var(--text-muted)] truncate max-w-xs">
            {product.url}
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-around gap-4 w-full md:w-auto">
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold">Schema:</span>
            <StatusBadge
              tone={product.schema_valid ? "pass" : "warn"}
              label={product.schema_valid ? "Valid" : "Missing"}
            />
          </div>
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold">Stock:</span>
            <span className={product.stock_status === "out_of_stock" ? "text-[var(--accent-coral)]" : "text-[var(--accent-mint)]"}>
              {product.stock_status ?? "—"}
            </span>
          </div>
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold">Price:</span>
            <span className="font-mono text-[var(--accent-gold)]">
              {product.price ?? "—"}
            </span>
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
