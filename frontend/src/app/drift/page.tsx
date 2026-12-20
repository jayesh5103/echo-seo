"use client";

import React, { useEffect, useState } from "react";
import { Camera, GitCompare } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge, BadgeTone } from "@/components/ui/StatusBadge";
import {
  DriftBaselineDto,
  DriftComparisonDto,
  PropertyDto,
  apiRequest,
} from "@/lib/api";

function diffTone(sev: string): BadgeTone {
  if (sev === "Critical") return "critical";
  if (sev === "Warning") return "warn";
  return "info";
}

export default function DriftPage() {
  const [properties, setProperties] = useState<PropertyDto[]>([]);
  const [selectedPropId, setSelectedPropId] = useState("");
  const [baselines, setBaselines] = useState<DriftBaselineDto[]>([]);
  const [comparison, setComparison] = useState<DriftComparisonDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function refreshBaselines(propId: string) {
    const list = await apiRequest<DriftBaselineDto[]>(
      `/api/v1/drift/baselines?property_id=${propId}`
    );
    setBaselines(list);
  }

  useEffect(() => {
    let active = true;
    async function init() {
      setLoading(true);
      try {
        const props = await apiRequest<PropertyDto[]>("/api/v1/properties");
        if (!active) return;
        setProperties(props);
        if (props.length > 0) {
          setSelectedPropId(props[0].id);
          await refreshBaselines(props[0].id);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Sign in to view drift baselines");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, []);

  async function handleCapture() {
    if (!selectedPropId) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest<DriftBaselineDto>("/api/v1/drift/baselines", {
        method: "POST",
        body: JSON.stringify({
          property_id: selectedPropId,
          label: `Snapshot ${new Date().toISOString().slice(0, 10)}`,
        }),
      });
      await refreshBaselines(selectedPropId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Baseline capture failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleCompare(baselineId: string) {
    setBusy(true);
    setError(null);
    try {
      const cmp = await apiRequest<DriftComparisonDto>(
        `/api/v1/drift/baselines/${baselineId}/compare`,
        {
          method: "POST",
          body: JSON.stringify({}),
        }
      );
      setComparison(cmp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell
      title="Drift & Regression Monitor"
      subtitle="17-rule SEO, Schema, CWV, and WCAG regression guard across deployments"
      primaryAction={
        selectedPropId ? (
          <PillButton onClick={() => void handleCapture()} disabled={busy}>
            <Camera className="h-4 w-4" aria-hidden="true" />
            <span>{busy ? "Capturing..." : "Capture Baseline"}</span>
          </PillButton>
        ) : (
          <PillButton href="/properties/new">Add Property</PillButton>
        )
      }
    >
      {loading ? (
        <SkeletonBlock className="h-44" />
      ) : error ? (
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">{error}</p>
        </GlassCard>
      ) : properties.length === 0 ? (
        <GlassCard>
          <p className="text-sm text-[var(--text-secondary)]">
            Register a property first to capture drift baselines.
          </p>
        </GlassCard>
      ) : (
        <div className="space-y-6">
          {baselines.length === 0 ? (
            <GlassCard>
              <div className="space-y-2">
                <StatusBadge tone="info" label="No Baselines Yet" />
                <p className="text-sm text-[var(--text-secondary)]">
                  Capture a known-good snapshot before deploying changes so EchoSEO can catch
                  accidental noindex tags, canonical hijacks, schema deletions, and WCAG regressions.
                </p>
              </div>
            </GlassCard>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {baselines.map((b) => (
                <GlassCard key={b.id} className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-white">
                      {b.label || b.url}
                    </span>
                    <StatusBadge tone="info" label={`HTTP ${b.status_code ?? "—"}`} />
                  </div>
                  <p className="text-xs text-[var(--text-secondary)] truncate">{b.url}</p>
                  <PillButton
                    variant="secondary"
                    onClick={() => void handleCompare(b.id)}
                    disabled={busy}
                  >
                    <GitCompare className="h-4 w-4" aria-hidden="true" />
                    <span>Compare Live Now</span>
                  </PillButton>
                </GlassCard>
              ))}
            </div>
          )}

          {comparison ? (
            <GlassCard className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-semibold text-white">Comparison Diffs</h2>
                {comparison.critical_count === 0 && comparison.warning_count === 0 ? (
                  <StatusBadge tone="pass" label="No SEO/WCAG Regressions" />
                ) : (
                  <StatusBadge
                    tone={comparison.critical_count > 0 ? "critical" : "warn"}
                    label={`${comparison.critical_count} Critical · ${comparison.warning_count} Warning`}
                  />
                )}
              </div>

              {comparison.diff_results_json.length === 0 ? (
                <p className="text-sm text-[var(--text-secondary)]">
                  Live DOM matches baseline SHA-256, schema, canonical, and WCAG snapshots.
                </p>
              ) : (
                <div className="space-y-3">
                  {comparison.diff_results_json.map((d) => (
                    <div
                      key={d.rule_id}
                      className="rounded-[var(--radius-inner)] border border-[var(--border-subtle)] p-3.5 space-y-1.5"
                    >
                      <div className="flex items-center gap-2">
                        <StatusBadge tone={diffTone(d.severity)} label={d.severity} />
                        <span className="text-sm font-semibold text-white">{d.title}</span>
                      </div>
                      <p className="text-xs text-[var(--text-secondary)]">
                        {d.field}: {String(d.old_value ?? "—")} → {String(d.new_value ?? "—")}
                      </p>
                      <p className="text-xs text-white/90">{d.remediation}</p>
                    </div>
                  ))}
                </div>
              )}
            </GlassCard>
          ) : null}
        </div>
      )}
    </AppShell>
  );
}
