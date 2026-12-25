"use client";

import React, { useState, useEffect } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui";
import { GlassButton } from "@/components/ui";
import { GlassInput } from "@/components/ui/GlassInput";
import { apiRequest } from "@/lib/api";

export default function NewAuditPage() {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [auditId, setAuditId] = useState<string | null>(null);
  const [isFreeAudit, setIsFreeAudit] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const urlParam = params.get("url");
    if (urlParam) setUrl(urlParam);
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<{ audit_id: string; is_free?: boolean }>(
        "/api/v1/audits/free",
        { method: "POST", body: JSON.stringify({ target_url: url }) }
      );
      setAuditId(res.audit_id);
      setIsFreeAudit(res.is_free ?? false);
      window.location.href = `/audits/${res.audit_id}`;
    } catch (err: any) {
      setError(err instanceof Error ? err.message : "Failed to launch audit");
      setLoading(false);
    }
  }

  if (auditId) {
    window.location.href = `/audits/${auditId}`;
    return null;
  }

  return (
    <div className="min-h-screen bg-[var(--surface-canvas)] text-[var(--text-primary)]">
      <GlassCard className="max-w-2xl mx-auto mt-20 sm:mt-32">
        <div className="space-y-6">
          <div className="text-center">
            <h1 className="text-2xl font-semibold text-white">New Audit</h1>
            <p className="text-sm text-[var(--text-secondary)]">Enter any website URL to run a full SEO, AEO, GEO &amp; WCAG 2.2 audit.</p>
          </div>
          {error ? (
            <div className="rounded-[var(--radius-inner)] bg-[var(--accent-coral)]/15 border border-[var(--accent-coral)]/40 p-3 text-sm text-[var(--accent-coral)]">{error}</div>
          ) : null}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="url" className="block text-xs font-medium text-[var(--text-secondary)]">Website URL</label>
              <GlassInput id="url" type="url" required value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://example.com" />
            </div>
            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-[var(--text-secondary)]">Audit scope</label>
              <div className="flex gap-2">
                <button type="button" className="min-h-[44px] px-4 py-2 rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-white/5 px-3 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)] hover:bg-white/10">Full</button>
                <button type="button" className="min-h-[44px] px-4 py-2 rounded-[var(--radius-inner)] border border-[var(--border-subtle)] bg-white/5 px-3 text-sm text-white text-[var(--text-secondary)] hover:bg-white/10">Quick</button>
              </div>
            </div>
            <GlassButton type="submit" disabled={loading || !url} variant="primary" className="w-full">{loading ? "Starting audit..." : "Start Audit"}</GlassButton>
          </form>
        </div>
      </GlassCard>
    </div>
  );
}
