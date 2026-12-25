"use client";

import React from "react";
import { ArrowRight, LayoutDashboard, BarChart3, Sparkles, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { GlassPanel, GlowOrb, GradientText, GlassButton, ScoreRing } from "@/components/ui";

export default function HomePage() {
  return (
    <div className="relative min-h-screen flex flex-col bg-[var(--surface-canvas)] text-[var(--text-primary)] overflow-x-hidden">
      <div className="relative min-h-[700px] flex flex-col items-center justify-center px-4 sm:px-6 lg:px-8 overflow-hidden">
        <GlowOrb color="lavender" size="xl" x="-10%" y="-10%" animate opacity="15" />
        <GlowOrb color="mint" size="lg" x="90%" y="-20%" animate opacity="10" />
        <GlowOrb color="gold" size="xl" x="-20%" y="80%" animate opacity="10" />
        <GlowOrb color="coral" size="md" x="80%" y="70%" animate opacity="8" />
        <div className="relative z-10 max-w-7xl mx-auto flex flex-col items-center text-center py-20 sm:py-32">
          <div className="flex items-center justify-center gap-2 mb-6">
            <div className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-lavender)]/10 px-3 py-1 text-xs font-medium text-[var(--accent-lavender-text)] border border-[var(--accent-lavender)]/30">
              <span className="w-2 h-2 rounded-full bg-[var(--accent-mint)] animate-pulse" />
              <span>New: AI-powered SEO &amp; WCAG 2.2 audits</span>
            </div>
          </div>
          <h1 className="text-4xl sm:text-5xl lg:text-7xl font-bold tracking-tight leading-tight text-white mb-6">
            <GradientText gradient="lavender-mint">Unified SEO</GradientText>{" "}
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-[var(--accent-gold)] via-[var(--accent-coral)] to-[var(--accent-lavender)]">
              Intelligence Platform
            </span>
          </h1>
          <p className="text-lg sm:text-xl text-[var(--text-secondary)] max-w-2xl mx-auto mb-10 leading-relaxed">
            Unified SEO, AEO, GEO &amp; WCAG 2.2 audit engine. Crawl any website,
            get human-readable findings, download executive PDF reports, and track
            drift over time — all in one command center.
          </p>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 mb-12">
            <div className="relative group">
              <input id="audit-url" type="url" placeholder="https://example.com" className="w-full sm:w-[400px] min-h-[52px] rounded-full border border-[var(--border-subtle)] bg-white/5 px-4 pr-16 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)] transition-colors" />
              <GlassButton variant="primary" onClick={() => {
                const url = document.getElementById("audit-url") as HTMLInputElement | null;
                if (url?.value) {
                  window.location.href = `/audits/new?url=${encodeURIComponent(url.value)}`;
                } else {
                  url?.focus();
                }
              }} className="absolute right-1 top-1 bottom-1 px-6">
                Start Audit
              </GlassButton>
            </div>
            <p className="text-xs text-[var(--text-secondary)] mt-2 sm:mt-0">
              Free trial: 3 audits • No credit card required
            </p>
          </div>
          <div className="mt-12 flex flex-wrap items-center justify-center gap-8 sm:gap-12 opacity-60">
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-white">4.9/5</span>
              <span className="text-[var(--accent-mint)] font-bold text-sm">★</span>
            </div>
            <div className="h-6 w-[1px] bg-white/20" />
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-white">10,000+</span>
              <span className="text-[var(--text-secondary)] text-xs">sites audited</span>
            </div>
            <div className="h-6 w-[1px] bg-white/20" />
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-white">99.9%</span>
              <span className="text-[var(--text-secondary)] text-xs">uptime</span>
            </div>
          </div>
        </div>
      </div>
      <div className="bg-[var(--surface-glass-1)]/50 border-t border-[var(--border-subtle)] py-20 sm:py-32">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col items-center text-center mb-16">
            <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-white mb-4">Four pillars. One command center.</h2>
            <p className="text-lg text-[var(--text-secondary)] max-w-2xl mx-auto">Audit SEO, AEO, GEO &amp; WCAG 2.2 accessibility in one unified scan. Get plain-English findings, fix kits, and executive reports.</p>
          </div>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4 max-w-7xl mx-auto">
            <div className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] hover:border-[var(--accent-lavender)]/50 transition-all group">
              <div className="w-12 h-12 rounded-lg flex items-center justify-center mb-4 bg-[var(--accent-lavender)]/10 text-[var(--accent-lavender)] border-[var(--accent-lavender)]/30"><BarChart3 className="w-6 h-6" /></div>
              <h3 className="text-lg font-semibold text-white mb-2">Classic SEO</h3>
              <p className="text-sm text-[var(--text-secondary)] leading-relaxed">Technical, on-page, images, hreflang, schema, Core Web Vitals, and canonical analysis.</p>
            </div>
            <div className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] hover:border-[var(--accent-lavender)]/50 transition-all group">
              <div className="w-12 h-12 rounded-lg flex items-center justify-center mb-4 bg-[var(--accent-mint)]/10 text-[var(--accent-mint)] border-[var(--accent-mint)]/30"><Sparkles className="w-6 h-6" /></div>
              <h3 className="text-lg font-semibold text-white mb-2">AEO Answers</h3>
              <p className="text-sm text-[var(--text-secondary)] leading-relaxed">Direct answer blocks, PAA question headings, SXO page types, and entity graphs.</p>
            </div>
            <div className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] hover:border-[var(--accent-lavender)]/50 transition-all group">
              <div className="w-12 h-12 rounded-lg flex items-center justify-center mb-4 bg-[var(--accent-gold)]/10 text-[var(--accent-gold)] border-[var(--accent-gold)]/30"><ShieldCheck className="w-6 h-6" /></div>
              <h3 className="text-lg font-semibold text-white mb-2">GEO &amp; Agentic</h3>
              <p className="text-sm text-[var(--text-secondary)] leading-relaxed">AI bot citability, llms.txt, WebMCP readiness, and 17 AI bot policy matrix.</p>
            </div>
            <div className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)] hover:border-[var(--accent-lavender)]/50 transition-all group">
              <div className="w-12 h-12 rounded-lg flex items-center justify-center mb-4 bg-[var(--accent-coral)]/10 text-[var(--accent-coral)] border-[var(--accent-coral)]/30"><ShieldCheck className="w-6 h-6" /></div>
              <h3 className="text-lg font-semibold text-white mb-2">WCAG 2.2 POUR</h3>
              <p className="text-sm text-[var(--text-secondary)] leading-relaxed">Alpha-blended contrast, alt taxonomy, headings, keyboard focus, 24×24px touch targets, forms.</p>
            </div>
          </div>
        </div>
      </div>
      <div className="bg-[var(--surface-glass-1)] py-20 sm:py-32 border-t border-[var(--border-subtle)]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col items-center text-center mb-16">
            <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-white mb-4">Executive reports that close deals</h2>
            <p className="text-lg text-[var(--text-secondary)] max-w-2xl mx-auto">A4 executive PDF reports with plain-English findings, fix kits, and drift monitoring.</p>
          </div>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 max-w-7xl mx-auto">
            <div className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)]">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--surface-glass-3)] border border-[var(--border-subtle)]"><BarChart3 className="w-6 h-6" /></div>
                <div className="flex-1"><h3 className="text-lg font-semibold text-white">Executive Summary</h3><p className="text-sm text-[var(--text-secondary)]">Overall health score, top priorities, quick wins, and business impact summary.</p></div>
              </div>
              <div className="flex items-center justify-between pt-4 border-t border-[var(--border-subtle)]">
                <div className="text-right"><div className="text-xl font-bold text-white">1 page</div><div className="text-xs text-[var(--text-secondary)]">Quick read</div></div>
                <Link href="/reports" className="text-xs font-medium text-[var(--accent-lavender)] hover:text-[var(--accent-lavender-hover)] underline-offset-2">View report →</Link>
              </div>
            </div>
            <div className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)]">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--surface-glass-3)] border border-[var(--border-subtle)]"><LayoutDashboard className="w-6 h-6" /></div>
                <div className="flex-1"><h3 className="text-lg font-semibold text-white">Full Audit Report</h3><p className="text-sm text-[var(--text-secondary)]">All findings by pillar with fix kits, screenshots, and remediation steps.</p></div>
              </div>
              <div className="flex items-center justify-between pt-4 border-t border-[var(--border-subtle)]">
                <div className="text-right"><div className="text-xl font-bold text-white">A4 PDF</div><div className="text-xs text-[var(--text-secondary)]">Print-ready</div></div>
                <Link href="/reports" className="text-xs font-medium text-[var(--accent-lavender)] hover:text-[var(--accent-lavender-hover)] underline-offset-2">View report →</Link>
              </div>
            </div>
            <div className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)]">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--surface-glass-3)] border border-[var(--border-subtle)]"><BarChart3 className="w-6 h-6" /></div>
                <div className="flex-1"><h3 className="text-lg font-semibold text-white">AI Visibility</h3><p className="text-sm text-[var(--text-secondary)]">AI bot citability score, llms.txt compliance, and GEO readiness analysis.</p></div>
              </div>
              <div className="flex items-center justify-between pt-4 border-t border-[var(--border-subtle)]">
                <div className="text-right"><div className="text-xl font-bold text-white">X/N</div><div className="text-xs text-[var(--text-secondary)]">AI crawler score</div></div>
                <Link href="/reports" className="text-xs font-medium text-[var(--accent-lavender)] hover:text-[var(--accent-lavender-hover)] underline-offset-2">View report →</Link>
              </div>
            </div>
          </div>
        </div>
      </div>
      <div className="py-20 sm:py-32">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col items-center text-center mb-16">
            <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-white">How it works</h2>
            <p className="text-lg text-[var(--text-secondary)] max-w-2xl mx-auto">From URL to actionable report in under 60 seconds.</p>
          </div>
          <div className="grid gap-8 sm:grid-cols-3 max-w-6xl mx-auto">
            <div className="flex flex-col items-center text-center">
              <div className="w-12 h-12 rounded-full bg-[var(--accent-lavender)]/10 text-[var(--accent-lavender-text)] flex items-center justify-center mb-4"><span className="text-xl">1</span></div>
              <h3 className="text-lg font-semibold text-white mb-2">Enter any URL</h3>
              <p className="text-sm text-[var(--text-secondary)] text-center max-w-md">Paste any website URL — blog, e-commerce store, or local business site.</p>
            </div>
            <div className="flex flex-col items-center text-center">
              <div className="w-12 h-12 rounded-full bg-[var(--accent-mint)]/10 text-[var(--accent-mint-text)] flex items-center justify-center mb-4"><span className="text-xl">2</span></div>
              <h3 className="text-lg font-semibold text-white mb-2">EchoSEO audits</h3>
              <p className="text-sm text-[var(--text-secondary)] text-center max-w-md">Our crawler analyzes all 4 pillars: SEO, AEO, GEO, and WCAG 2.2.</p>
            </div>
            <div className="flex flex-col items-center text-center">
              <div className="w-12 h-12 rounded-full bg-[var(--accent-gold)]/10 text-[var(--accent-gold-text)] flex items-center justify-center mb-4"><span className="text-xl">3</span></div>
              <h3 className="text-lg font-semibold text-white mb-2">Get your report</h3>
              <p className="text-sm text-[var(--text-secondary)] text-center max-w-md">Download an executive PDF with plain-English findings and fix kits.</p>
            </div>
          </div>
        </div>
      </div>
      <div className="py-20 sm:py-32">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <GlassPanel className="py-16 px-8 sm:px-12 rounded-[var(--radius-card)] border border-[var(--border-subtle)] relative overflow-hidden">
            <GlowOrb color="lavender" size="xl" x="-20%" y="-20%" animate opacity="10" />
            <GlowOrb color="mint" size="lg" x="80%" y="80%" animate opacity="10" />
            <div className="relative z-10 flex flex-col items-center text-center">
              <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-white">Ready to audit your site?</h2>
              <p className="text-lg text-[var(--text-secondary)] mb-8 max-w-2xl mx-auto">Run your first audit free. Get plain-English findings and a downloadable executive report.</p>
              <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
                <div className="flex items-center gap-2">
                  <input id="audit-url-2" type="url" placeholder="https://example.com" className="w-full sm:w-[320px] min-h-[52px] rounded-full border border-[var(--border-subtle)] bg-white/5 px-4 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)] transition-colors" />
                  <GlassButton variant="primary" onClick={() => {
                    const url = document.getElementById("audit-url-2") as HTMLInputElement | null;
                    if (url?.value) {
                      window.location.href = `/audits/new?url=${encodeURIComponent(url.value)}`;
                    } else {
                      url?.focus();
                    }
                  }}>
                    Start Free Audit
                  </GlassButton>
                </div>
                <p className="text-xs text-[var(--text-secondary)] mt-4 sm:mt-0 sm:ml-4">3 free audits remaining this month</p>
              </div>
            </div>
          </GlassPanel>
        </div>
      </div>
    </div>
  );
}
