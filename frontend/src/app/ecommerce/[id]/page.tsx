"use client";

import React, { useEffect, useState } from "react";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  ProductDto,
  ProductChangeDto,
  apiRequest,
} from "@/lib/api";
import { ChangeHistoryTable } from "@/components/ChangeHistoryTable";

export default function ProductDetailPage() {
  const productId = window.location.pathname.split("/").pop() ?? "";
  const [product, setProduct] = useState<ProductDto | null>(null);
  const [changes, setChanges] = useState<ProductChangeDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!productId) return;
      setLoading(true);
      try {
        const [prodRes, changesRes] = await Promise.all([
          apiRequest<ProductDto>(`/api/v1/ecommerce/${productId}`),
          apiRequest<ProductChangeDto[]>(
            `/api/v1/ecommerce/${productId}/changes`
          ),
        ]);
        if (!active) return;
        setProduct(prodRes);
        setChanges(changesRes);
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Product not found.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [productId]);

  useEffect(() => {
    const handler = () => {
      void apiRequest<ProductDto>(`/api/v1/ecommerce/${productId}`).then((data) => {
        setProduct(data);
      });
      void apiRequest<ProductChangeDto[]>(
        `/api/v1/ecommerce/${productId}/changes`
      ).then((data) => setChanges(data));
    };
    window.addEventListener("product-updated", handler);
    return () => window.removeEventListener("product-updated", handler);
  }, [productId]);

  const handleRefresh = async () => {
    setLoading(true);
    try {
      const [prodRes, changesRes] = await Promise.all([
        apiRequest<ProductDto>(`/api/v1/ecommerce/${productId}`),
        apiRequest<ProductChangeDto[]>(
          `/api/v1/ecommerce/${productId}/changes`
        ),
      ]);
      setProduct(prodRes);
      setChanges(changesRes);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  };

  const handleCheckSchema = async () => {
    try {
      await apiRequest(`/api/v1/ecommerce/${productId}/check-schema`, {
        method: "POST",
      });
      await handleRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Schema check failed.");
    }
  };

  if (loading) {
    return (
      <AppShell title="Product" subtitle="E-commerce detail">
        <div className="space-y-4">
          <SkeletonBlock className="h-32" />
          <SkeletonBlock className="h-64" />
        </div>
      </AppShell>
    );
  }

  if (error || !product) {
    return (
      <AppShell title="Product" subtitle="E-commerce detail">
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">
            {error ?? "Product not found."}
          </p>
          <PillButton href="/ecommerce">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to E-commerce</span>
          </PillButton>
        </GlassCard>
      </AppShell>
    );
  }

  return (
    <AppShell
      title={product.title ?? product.url}
      subtitle={product.url}
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            variant="secondary"
            onClick={handleCheckSchema}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Check Schema</span>
          </PillButton>
          <PillButton
            variant="secondary"
            onClick={handleRefresh}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Refresh</span>
          </PillButton>
          <PillButton href="/ecommerce" variant="ghost">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back</span>
          </PillButton>
        </div>
      }
    >
      <div className="space-y-6">
        {/* Product info */}
        <GlassCard variant="elevated">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <StatusBadge
                  tone={product.schema_valid ? "pass" : "warn"}
                  label={
                    product.schema_valid ? "Schema Valid" : "Schema Missing"
                  }
                />
                <span className="text-xs text-[var(--text-secondary)]">
                  SKU: {product.sku ?? "—"}
                </span>
              </div>
              <p className="text-sm text-[var(--text-secondary)] truncate max-w-md">
                {product.url}
              </p>
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Price: {product.price ?? "—"} • Stock:{" "}
                {product.stock_status ?? "—"}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-[var(--text-secondary)]">
                Last checked:
              </span>
              <span className="text-xs text-[var(--text-muted)] font-mono">
                {new Date(product.last_checked).toLocaleDateString()}
              </span>
            </div>
          </div>
        </GlassCard>

        <div className="grid gap-4 md:grid-cols-4">
          <GlassCard className="md:col-span-4 lg:col-span-2">
            <ChangeHistoryTable changes={changes} />
          </GlassCard>
        </div>
      </div>
    </AppShell>
  );
}
