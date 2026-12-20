"use client";

import React, { useState } from "react";
import { Sparkles, CheckCircle2 } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { ScoreRing } from "@/components/ui/ScoreRing";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";

interface AnalysisResult {
  eeat_score: number;
  aeo_readiness_score: number;
  ready_to_publish: boolean;
  pre_publish_checks: Array<{
    id: string;
    label: string;
    passed: boolean;
    detail: string;
  }>;
  blog_posting_jsonld: string;
}

export default function BlogStudioPage() {
  const [title, setTitle] = useState("What Is Answer Engine Optimization?");
  const [metaDesc, setMetaDesc] = useState("");
  const [authorName, setAuthorName] = useState("");
  const [targetKeyword, setTargetKeyword] = useState("answer engine optimization");
  const [markdownBody, setMarkdownBody] = useState("");
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [humanizerSummary, setHumanizerSummary] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [working, setWorking] = useState(false);

  async function handleAnalyze() {
    setWorking(true);
    setError(null);
    try {
      const res = await apiRequest<AnalysisResult>("/api/v1/blog/analyze", {
        method: "POST",
        body: JSON.stringify({
          title,
          markdown_body: markdownBody,
          meta_description: metaDesc || null,
          author_name: authorName || null,
          target_keyword: targetKeyword || null,
        }),
      });
      setAnalysis(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in to run Blog Studio analysis");
    } finally {
      setWorking(false);
    }
  }

  async function handleHumanize() {
    setWorking(true);
    setError(null);
    try {
      const res = await apiRequest<{
        cleaned_text: string;
        watermarks_removed: number;
        cliches_replaced: number;
      }>("/api/v1/blog/humanize", {
        method: "POST",
        body: JSON.stringify({ text: markdownBody, apply_cliche_swaps: true }),
      });
      setMarkdownBody(res.cleaned_text);
      setHumanizerSummary(
        `Removed ${res.watermarks_removed} invisible watermarks and replaced ${res.cliches_replaced} AI clichés.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Humanizer failed");
    } finally {
      setWorking(false);
    }
  }

  return (
    <AppShell
      title="Blog & Content Studio"
      subtitle="E-E-A-T (Who/How/Why), AEO 40–60w answer checks, watermark stripper & Pre-Publish Gate"
      primaryAction={
        <PillButton onClick={() => void handleAnalyze()} disabled={working}>
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
          <span>{working ? "Analyzing..." : "Audit Draft"}</span>
        </PillButton>
      }
    >
      {error ? (
        <GlassCard>
          <p className="text-sm text-[var(--accent-coral)]">{error}</p>
        </GlassCard>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-12">
        <GlassCard className="lg:col-span-7 space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="draft-title" className="block text-xs font-medium text-[var(--text-secondary)]">
              Post Title (30–60 chars optimal)
            </label>
            <input
              id="draft-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="draft-kw" className="block text-xs font-medium text-[var(--text-secondary)]">
                Target Keyword
              </label>
              <input
                id="draft-kw"
                type="text"
                value={targetKeyword}
                onChange={(e) => setTargetKeyword(e.target.value)}
                className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="draft-author" className="block text-xs font-medium text-[var(--text-secondary)]">
                Author Name (Who Signal)
              </label>
              <input
                id="draft-author"
                type="text"
                value={authorName}
                onChange={(e) => setAuthorName(e.target.value)}
                placeholder="Jane Doe"
                className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="draft-meta" className="block text-xs font-medium text-[var(--text-secondary)]">
              Meta Description (70–160 chars)
            </label>
            <input
              id="draft-meta"
              type="text"
              value={metaDesc}
              onChange={(e) => setMetaDesc(e.target.value)}
              className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="draft-md" className="block text-xs font-medium text-[var(--text-secondary)]">
              Article Markdown Draft
            </label>
            <textarea
              id="draft-md"
              rows={10}
              value={markdownBody}
              onChange={(e) => setMarkdownBody(e.target.value)}
              placeholder="Paste your Markdown draft to check E-E-A-T, AEO 40-60w answers, and hidden watermarks..."
              className="w-full rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 p-3.5 text-sm text-white font-mono"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <PillButton variant="secondary" onClick={() => void handleHumanize()} disabled={working}>
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              <span>Clean Watermarks &amp; Clichés</span>
            </PillButton>
            {humanizerSummary ? (
              <span className="text-xs text-[var(--accent-mint)]">{humanizerSummary}</span>
            ) : null}
          </div>
        </GlassCard>

        <div className="lg:col-span-5 space-y-4">
          {!analysis ? (
            <GlassCard>
              <StatusBadge tone="info" label="Pre-Publish Gate" />
              <p className="pt-3 text-sm text-[var(--text-secondary)]">
                Paste your draft and click &ldquo;Audit Draft&rdquo; to evaluate E-E-A-T,
                direct-answer readiness, readability, and verified BlogPosting JSON-LD.
              </p>
            </GlassCard>
          ) : (
            <>
              <GlassCard className="flex items-center justify-around">
                <ScoreRing label="E-E-A-T" score={analysis.eeat_score} />
                <ScoreRing label="AEO Fit" score={analysis.aeo_readiness_score} />
                <StatusBadge
                  tone={analysis.ready_to_publish ? "pass" : "warn"}
                  label={analysis.ready_to_publish ? "Ready to Publish" : "Needs Edits"}
                />
              </GlassCard>

              <GlassCard className="space-y-2.5">
                <h2 className="text-base font-semibold text-white">Pre-Publish Checklist</h2>
                {analysis.pre_publish_checks.map((c) => (
                  <div
                    key={c.id}
                    className="flex items-center justify-between gap-2 text-xs border-b border-[var(--border-subtle)] pb-2"
                  >
                    <div>
                      <div className="font-medium text-white">{c.label}</div>
                      <div className="text-[var(--text-secondary)]">{c.detail}</div>
                    </div>
                    <StatusBadge
                      tone={c.passed ? "pass" : "warn"}
                      label={c.passed ? "PASS" : "FIX"}
                    />
                  </div>
                ))}
              </GlassCard>

              <GlassCard className="space-y-2">
                <h2 className="text-sm font-semibold text-white">BlogPosting JSON-LD</h2>
                <pre className="overflow-x-auto rounded-[var(--radius-inner)] bg-black/40 p-3 text-xs text-[var(--accent-mint)] font-mono">
                  {analysis.blog_posting_jsonld}
                </pre>
              </GlassCard>
            </>
          )}
        </div>
      </div>
    </AppShell>
  );
}
