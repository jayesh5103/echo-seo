"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { AuditRunDto, PropertyDto, apiRequest } from "@/lib/api";

const ASSET_TYPES = [
  { value: "website", label: "Website / SaaS" },
  { value: "blog", label: "Blog / Publisher" },
  { value: "ecommerce", label: "E-commerce Store" },
  { value: "local", label: "Local Business" },
  { value: "agency", label: "Agency Client" },
];

export default function NewPropertyPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [rootUrl, setRootUrl] = useState("");
  const [assetType, setAssetType] = useState("website");
  const [gscUri, setGscUri] = useState("");
  const [ga4Id, setGa4Id] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const prop = await apiRequest<PropertyDto>("/api/v1/properties", {
        method: "POST",
        body: JSON.stringify({
          name,
          root_url: rootUrl,
          asset_type: assetType,
          gsc_property_uri: gscUri.trim() || null,
          ga4_property_id: ga4Id.trim() || null,
        }),
      });
      const audit = await apiRequest<AuditRunDto>("/api/v1/audits", {
        method: "POST",
        body: JSON.stringify({
          property_id: prop.id,
          audit_scope: "full",
          max_pages: 20,
        }),
      });
      router.push(`/audits/${audit.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create property");
      setSaving(false);
    }
  }

  return (
    <AppShell
      title="Add Property"
      subtitle="Register a website, blog, or store and launch its initial 4-pillar audit"
      primaryAction={
        <PillButton href="/workspace" variant="secondary">
          Back to Workspace
        </PillButton>
      }
    >
      <GlassCard className="max-w-2xl">
        <form onSubmit={handleSubmit} className="space-y-4">
          {error ? (
            <div role="alert" className="rounded-[var(--radius-inner)] bg-[var(--accent-coral)]/15 border border-[var(--accent-coral)]/40 p-3 text-sm text-[var(--accent-coral)]">
              {error}
            </div>
          ) : null}

          <div className="space-y-1.5">
            <label htmlFor="prop-name" className="block text-xs font-medium text-[var(--text-secondary)]">
              Property Name
            </label>
            <input
              id="prop-name"
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Acme Tech Blog"
              className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="prop-url" className="block text-xs font-medium text-[var(--text-secondary)]">
              Root URL (HTTPS)
            </label>
            <input
              id="prop-url"
              type="url"
              required
              value={rootUrl}
              onChange={(e) => setRootUrl(e.target.value)}
              placeholder="https://example.com"
              className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="asset-type" className="block text-xs font-medium text-[var(--text-secondary)]">
              Asset Classification
            </label>
            <select
              id="asset-type"
              value={assetType}
              onChange={(e) => setAssetType(e.target.value)}
              className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-[#17131d] px-3.5 text-sm text-white"
            >
              {ASSET_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="gsc-uri" className="block text-xs font-medium text-[var(--text-secondary)]">
                Optional GSC Property URI
              </label>
              <input
                id="gsc-uri"
                type="text"
                value={gscUri}
                onChange={(e) => setGscUri(e.target.value)}
                placeholder="sc-domain:example.com"
                className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="ga4-id" className="block text-xs font-medium text-[var(--text-secondary)]">
                Optional GA4 Property ID
              </label>
              <input
                id="ga4-id"
                type="text"
                value={ga4Id}
                onChange={(e) => setGa4Id(e.target.value)}
                placeholder="properties/123456789"
                className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
              />
            </div>
          </div>

          <div className="pt-2">
            <PillButton type="submit" disabled={saving}>
              {saving ? "Saving & Launching..." : "Save & Run First Audit"}
            </PillButton>
          </div>
        </form>
      </GlassCard>
    </AppShell>
  );
}
