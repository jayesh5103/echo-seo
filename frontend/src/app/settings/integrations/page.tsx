"use client";

import React, { useEffect, useState } from "react";
import { KeyRound, ShieldCheck, Trash2 } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { GoogleConnectionDto, apiRequest } from "@/lib/api";

export default function IntegrationsPage() {
  const [connections, setConnections] = useState<GoogleConnectionDto[]>([]);
  const [apiKey, setApiKey] = useState("");
  const [saJson, setSaJson] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadConnections() {
    try {
      const rows = await apiRequest<GoogleConnectionDto[]>("/api/v1/google/connections");
      setConnections(rows);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in to manage Google integrations");
    }
  }

  useEffect(() => {
    void loadConnections();
  }, []);

  async function handleOAuthStart() {
    setError(null);
    try {
      const res = await apiRequest<{ authorization_url: string }>(
        "/api/v1/google/oauth/start",
        { method: "POST" }
      );
      window.location.href = res.authorization_url;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to start OAuth2");
    }
  }

  async function handleSaveApiKey(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiRequest("/api/v1/google/api-key", {
        method: "POST",
        body: JSON.stringify({ api_key: apiKey, label: "PSI / CrUX API Key" }),
      });
      setApiKey("");
      setMessage("API key encrypted and stored in Tier 0 vault.");
      await loadConnections();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save API key");
    }
  }

  async function handleSaveServiceAccount(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiRequest("/api/v1/google/service-account", {
        method: "POST",
        body: JSON.stringify({ service_account_json: saJson }),
      });
      setSaJson("");
      setMessage("Service Account JSON validated and encrypted.");
      await loadConnections();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid Service Account JSON");
    }
  }

  async function handleDelete(id: string) {
    await apiRequest(`/api/v1/google/connections/${id}`, { method: "DELETE" });
    await loadConnections();
  }

  return (
    <AppShell
      title="Google & API Vault"
      subtitle="Least-privilege OAuth2 PKCE, Service Account JSON, and Tier 0 PSI/CrUX keys (AES-256-GCM)"
      primaryAction={
        <PillButton onClick={() => void handleOAuthStart()}>
          <ShieldCheck className="h-4 w-4" aria-hidden="true" />
          <span>Connect Google (OAuth2)</span>
        </PillButton>
      }
    >
      {error ? (
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">{error}</p>
        </GlassCard>
      ) : null}
      {message ? (
        <GlassCard variant="mint">
          <p className="text-sm font-medium">{message}</p>
        </GlassCard>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard>
          <form onSubmit={handleSaveApiKey} className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Tier 0: PSI &amp; CrUX API Key</h2>
              <StatusBadge tone="info" label="Tier 0" />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="google-api-key" className="block text-xs text-[var(--text-secondary)]">
                Google Cloud API Key
              </label>
              <input
                id="google-api-key"
                type="password"
                required
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="AIza..."
                className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
              />
            </div>
            <PillButton type="submit" variant="secondary">
              <KeyRound className="h-4 w-4" aria-hidden="true" />
              <span>Encrypt &amp; Save API Key</span>
            </PillButton>
          </form>
        </GlassCard>

        <GlassCard>
          <form onSubmit={handleSaveServiceAccount} className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Tier 2: Service Account JSON</h2>
              <StatusBadge tone="pass" label="GSC + GA4" />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="sa-json" className="block text-xs text-[var(--text-secondary)]">
                Service Account JSON Key
              </label>
              <textarea
                id="sa-json"
                rows={4}
                required
                value={saJson}
                onChange={(e) => setSaJson(e.target.value)}
                placeholder='{"type": "service_account", ...}'
                className="w-full rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 p-3 text-xs text-white font-mono"
              />
            </div>
            <PillButton type="submit" variant="secondary">
              <span>Validate &amp; Encrypt JSON</span>
            </PillButton>
          </form>
        </GlassCard>
      </div>

      <GlassCard className="space-y-3">
        <h2 className="text-base font-semibold text-white">Connected Credentials</h2>
        {connections.length === 0 ? (
          <p className="text-sm text-[var(--text-secondary)]">
            No Google credentials stored yet. Full crawl audits still run without Google APIs.
          </p>
        ) : (
          <div className="divide-y divide-[var(--border-subtle)]">
            {connections.map((c) => (
              <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="space-y-0.5">
                  <div className="text-sm font-medium text-white">
                    {c.google_email || c.auth_mode}
                  </div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Mode: {c.auth_mode} · Tier {c.credential_tier} · Status: {c.status}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge
                    tone={c.status === "active" ? "pass" : "warn"}
                    label={c.status.toUpperCase()}
                  />
                  <button
                    type="button"
                    aria-label={`Remove connection ${c.google_email || c.id}`}
                    onClick={() => void handleDelete(c.id)}
                    className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-full border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--accent-coral)]"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </GlassCard>
    </AppShell>
  );
}
