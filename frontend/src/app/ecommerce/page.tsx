"use client";

import React, { useEffect, useState } from "react";
import { ArrowRight, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  ApiError,
  ProductDto,
  apiRequest,
} from "@/lib/api";
import { AddProductForm } from "@/components/AddProductForm";
import { ProductCard } from "@/components/ProductCard";
import { SchemaStatusCard } from "@/components/SchemaStatusCard";

export default function EcommercePage() {
  const [products, setProducts] = useState<ProductDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest<ProductDto[]>("/api/v1/ecommerce");
        if (!active) return;
        setProducts(data);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setError("Sign in to access e-commerce tracking.");
        } else {
          setError(err instanceof Error ? err.message : "Failed to load products.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const handler = () => {
      void apiRequest<ProductDto[]>("/api/v1/ecommerce").then((data) => {
        setProducts(data);
      });
    };
    window.addEventListener("product-updated", handler);
    return () => window.removeEventListener("product-updated", handler);
  }, []);

  async function handleRefresh() {
    setLoading(true);
    try {
      const data = await apiRequest<ProductDto[]>("/api/v1/ecommerce");
      setProducts(data);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  }

  const invalidCount = products.filter((p) => !p.schema_valid).length;

  if (loading) {
    return (
      <AppShell title="E-commerce SEO" subtitle="Product schema, price & stock monitoring">
        <div className="grid gap-4 md:grid-cols-3">
          <SkeletonBlock className="h-56" />
          <SkeletonBlock className="h-56" />
          <SkeletonBlock className="h-56" />
        </div>
      </AppShell>
    );
  }

  if (error) {
    return (
      <AppShell title="E-commerce SEO" subtitle="Product schema, price & stock monitoring">
        <GlassCard>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <StatusBadge tone="warn" label="Authentication Required" />
              <p className="text-sm text-[var(--text-secondary)] pt-1">{error}</p>
            </div>
            <PillButton href="/auth/login">Sign In</PillButton>
          </div>
        </GlassCard>
      </AppShell>
    );
  }

  return (
    <AppShell
      title="E-commerce SEO"
      subtitle="Monitor product schema, price, and stock changes"
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            onClick={handleRefresh}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Refresh</span>
          </PillButton>
          <PillButton href="/properties/new" variant="secondary">
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
            <span>Add Property</span>
          </PillButton>
        </div>
      }
    >
      <div className="space-y-6">
        {products.length === 0 ? (
          <GlassCard>
            <div className="flex flex-col items-center gap-4 py-8 text-center">
              <StatusBadge tone="info" label="No Products Yet" />
              <h2 className="text-xl font-semibold text-white">
                Add your first product
              </h2>
              <p className="max-w-xl text-sm text-[var(--text-secondary)]">
                Track product pages for JSON-LD schema validity, price changes,
                and stock status monitoring.
              </p>
            </div>
          </GlassCard>
        ) : null}

        <SchemaStatusCard invalidCount={invalidCount} totalCount={products.length} />

        <div className="grid gap-4 md:grid-cols-3">
          {products.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>

        <GlassCard>
          <AddProductForm onAdd={() => {
            void apiRequest<ProductDto[]>("/api/v1/ecommerce").then((data) => {
              setProducts(data);
            });
          }} />
        </GlassCard>
      </div>
    </AppShell>
  );
}
