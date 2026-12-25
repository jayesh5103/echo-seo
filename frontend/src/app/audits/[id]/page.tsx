"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Check, Copy, Download, Wrench } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { GlassPanel } from "@/components/ui/GlassPanel";
import { PillButton } from "@/components/ui/PillButton";
import { GlassButton } from "@/components/ui/GlassButton";
import { ScoreRing } from "@/components/ui/ScoreRing";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge, BadgeTone } from "@/components/ui/StatusBadge";
import {
  API_BASE,
  AuditFindingDto,
  AuditRunDto,
  FixKitItemDto,
  apiRequest,
  formatScore,
} from "@/lib/api";

function severityTone(sev: string): BadgeTone {
  if (sev === "Critical" || sev === "High") return "critical";
  if (sev === "Medium") return "warn";
  return "info";
}

export default function AuditExplorerPage() {
  const params = useParams<{ id: string }>();
  const id = typeof params?.id === "string" ? params.id : "";
  const [audit, setAudit] = useState<AuditRunDto | null>(null);
  const [findings, setFindings] = useState<AuditFindingDto[]>([]);
  const [fixKit, setFixKit] = useState<FixKitItemDto[]>([]);
  const [pillarFilter, setPillarFilter] = useState<string>("ALL");
  const [showFixKit, setShowFixKit] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const [runRes, findRes, fixRes] = await Promise.all([
          apiRequest<AuditRunDto>(`/api/v1/audits/${id}`),
          apiRequest<AuditFindingDto[]>(`/api/v1/audits/${id}/findings`),
          apiRequest<FixKitItemDto[]>(`/api/v1/audits/${id}/fix-kit`),
        ]);
        if (!active) return;
        setAudit(runRes);
        setFindings(findRes);
        setFixKit(fixRes);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load audit");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [id]);

  // Poll while queued/running
  useEffect(() => {
    if (!audit || (audit.status !== "queued" && audit.status !== "running")) return;
    const timer = setInterval(async () => {
      try {
        const next = await apiRequest<AuditRunDto>(`/api/v1/audits/${id}`);
        setAudit(next);
        if (next.status === "completed") {
          const [findRes, fixRes] = await Promise.all([
            apiRequest<AuditFindingDto[]>(`/api/v1/audits/${id}/findings`),
            apiRequest<FixKitItemDto[]>(`/api/v1/audits/${id}/fix-kit`),
          ]);
          setFindings(findRes);
          setFixKit(fixRes);
        }
      } catch {
        // ignore transient poll error
      }
    }, 1500);
    return () => clearInterval(timer);
  }, [audit, id]);

  async function toggleResolved(finding: AuditFindingDto) {
    try {
      const updated = await apiRequest<AuditFindingDto>(
        `/api/v1/audits/${id}/findings/${finding.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ is_resolved: !finding.is_resolved }),
        }
      );
      setFindings((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
    } catch {
      // ignore
    }
  }

  async function copySnippet(item: FixKitItemDto) {
    await navigator.clipboard.writeText(item.content);
    setCopiedId(item.id);
    setTimeout(() => setCopiedId(null), 1800);
  }

  const visibleFindings =
    pillarFilter === "ALL"
      ? findings
      : findings.filter((f) => f.pillar === pillarFilter);

  return (
    <AppShell
      title="Audit Explorer"
      subtitle={audit ? `${audit.target_url} · ${audit.pages_crawled} pages` : "Loading audit..."}
      primaryAction={
        <div className="flex items-center gap-2">
          <PillButton onClick={() => setShowFixKit((s) => !s)}>
            <Wrench className="h-4 w-4" aria-hidden="true" />
            <span>{showFixKit ? "View Findings" : `Open Fix Kit (${fixKit.length})`}</span>
          </PillButton>
          <GlassButton
            variant="primary"
            onClick={() => {
              window.location.href = `/api/v1/reports/executive/${id}?format=pdf`;
            }}
            className="px-4"
          >
            <Download className="w-4 h-4" />
            <span className="hidden sm:inline">Download PDF</span>
          </GlassButton>
        </div>
      }
    >
      {loading ? (
        <div className="space-y-4">
          <SkeletonBlock className="h-32" />
          <SkeletonBlock className="h-64" />
        </div>
      ) : error || !audit ? (
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">{error ?? "Audit not found."}</p>
        </GlassCard>
      ) : (
        <div className="space-y-6">
          {audit.status !== "completed" ? (
            <GlassCard>
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-1">
                  <StatusBadge
                    tone={audit.status === "blocked_by_waf" || audit.status === "failed" ? "critical" : "info"}
                    label={`${audit.status.toUpperCase()} (${audit.progress_pct}%)`}
                  />
                  <p className="text-sm text-[var(--text-secondary)]">
                    {audit.error_message || `Stage: ${audit.current_stage ?? "queued"}`}
                  </p>
                </div>
              </div>
            </GlassCard>
          ) : null}

          <div className="grid gap-4 lg:grid-cols-12">
            <GlassCard variant="mint" className="lg:col-span-4 flex flex-col justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider">
                Overall Health Score
              </span>
              <div className="text-5xl font-bold tabular-nums py-2">
                {formatScore(audit.health_score)}
              </div>
              <div className="flex flex-wrap gap-2 pt-2">
                {(["json", "markdown", "html", "xlsx", "pdf", "zip"] as const).map((fmt) => (
                  <a
                    key={fmt}
                    href={`${API_BASE}/api/v1/exports/audits/${id}/${fmt}`}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-full bg-black/15 px-3 text-xs font-semibold hover:bg-black/25"
                  >
                    <Download className="h-3 w-3" aria-hidden="true" />
                    <span>{fmt.toUpperCase()}</span>
                  </a>
                ))}
              </div>
            </GlassCard>
            <GlassCard className="lg:col-span-8 flex flex-wrap items-center justify-around gap-4">
              <ScoreRing label="SEO" score={audit.seo_score} />
              <ScoreRing label="AEO" score={audit.aeo_score} />
              <ScoreRing label="GEO" score={audit.geo_score} />
              <ScoreRing label="WCAG 2.2" score={audit.wcag_score} />
            </GlassCard>
          </div>

          {showFixKit ? (
            <div className="space-y-4">
              {fixKit.length === 0 ? (
                <GlassCard>
                  <p className="text-sm text-[var(--text-secondary)]">
                    No remediation patches required for this audit.
                  </p>
                </GlassCard>
              ) : (
                fixKit.map((item) => (
                  <GlassCard key={item.id} className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h2 className="text-base font-semibold text-white">{item.filename}</h2>
                        <p className="text-xs text-[var(--text-secondary)]">
                          Target: {item.target_location}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge
                          tone={item.ready_to_paste ? "pass" : "warn"}
                          label={item.ready_to_paste ? "Ready to Paste" : "TO CONFIRM Fields"}
                        />
                        <PillButton variant="secondary" onClick={() => void copySnippet(item)}>
                          {copiedId === item.id ? (
                            <Check className="h-4 w-4" aria-hidden="true" />
                          ) : (
                            <Copy className="h-4 w-4" aria-hidden="true" />
                          )}
                          <span>{copiedId === item.id ? "Copied" : "Copy"}</span>
                        </PillButton>
                      </div>
                    </div>
                    {item.unconfirmed_facts_json.length > 0 ? (
                      <p className="text-xs text-[var(--accent-gold)]">
                        Confirm before deploying: {item.unconfirmed_facts_json.join(", ")}
                      </p>
                    ) : null}
                    <pre className="overflow-x-auto rounded-[var(--radius-inner)] bg-black/40 p-4 text-xs text-[var(--accent-mint)] font-mono">
                      {item.content}
                    </pre>
                  </GlassCard>
                ))
              )}
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2" role="tablist" aria-label="Pillar filter">
                {["ALL", "SEO", "AEO", "GEO", "WCAG"].map((p) => (
                  <button
                    key={p}
                    type="button"
                    role="tab"
                    aria-selected={pillarFilter === p}
                    onClick={() => setPillarFilter(p)}
                    className={`min-h-[44px] rounded-full px-4 text-sm font-medium border transition-colors ${
                      pillarFilter === p
                        ? "bg-[var(--accent-lavender)] text-[var(--accent-lavender-text)] border-transparent font-semibold"
                        : "border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-white"
                    }`}
                  >
                    {p}
                  </button>
                ))}
              </div>

              {visibleFindings.length === 0 ? (
                <GlassCard>
                  <p className="text-sm text-[var(--text-secondary)]">
                    No findings in this pillar filter.
                  </p>
                </GlassCard>
              ) : (
                visibleFindings.map((f) => (
                  <GlassCard key={f.id} className="space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge tone={severityTone(f.severity)} label={f.severity} />
                        <span className="text-xs font-semibold text-[var(--accent-lavender)]">
                          {f.pillar} · {f.category}
                          {f.wcag_level ? ` (WCAG ${f.wcag_level})` : ""}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => void toggleResolved(f)}
                        className="min-h-[44px] rounded-full border border-[var(--border-default)] px-3.5 text-xs font-medium text-white hover:bg-white/10"
                      >
                        {f.is_resolved ? "Resolved ✓" : "Mark Resolved"}
                      </button>
                    </div>
                    <h2 className="text-base font-semibold text-white">{f.title}</h2>
                    <p className="text-xs text-[var(--text-secondary)]">
                      <strong>Observed:</strong> {f.evidence}
                    </p>
                    <p className="text-sm text-white/90">
                      <strong>Fix:</strong> {f.recommendation}
                    </p>
                    <p className="text-xs font-mono text-[var(--accent-mint)]">
                      Verify: {f.verify_check}
                    </p>
                  </GlassCard>
                ))
              )}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
