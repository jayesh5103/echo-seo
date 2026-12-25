"use client";

import React from "react";
import Link from "next/link";
import { PillButton } from "@/components/ui/PillButton";
import { GlassButton } from "@/components/ui/GlassButton";
import { GlassCard } from "@/components/ui/GlassCard";
import { GlowOrb } from "@/components/ui/GlowOrb";
import { GradientText } from "@/components/ui/GradientText";
import { ArrowRight } from "lucide-react";
import { ScoreRing } from "@/components/ui/ScoreRing";

export function HeroSection() {
  return (
    <div className="relative min-h-[700px] flex flex-col items-center justify-center px-4 sm:px-6 lg:px-8 overflow-hidden">
      {/* Background glow orbs */}
      <GlowOrb color="lavender" size="xl" x="-10%" y="-10%" animate opacity="15" />
      <GlowOrb color="mint" size="lg" x="90%" y="-20%" animate opacity="10" />
      <GlowOrb color="gold" size="xl" x="-20%" y="80%" animate opacity="10" />
      <GlowOrb color="coral" size="md" x="80%" y="70%" animate opacity="8" />

      <div className="relative z-10 max-w-7xl mx-auto flex flex-col items-center text-center py-20 sm:py-32">
        {/* Pre-header */}
        <div className="flex items-center justify-center gap-2 mb-6">
          <div className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-lavender)]/10 px-3 py-1 text-xs font-medium text-[var(--accent-lavender-text)] border border-[var(--accent-lavender)]/30">
            <span className="w-2 h-2 rounded-full bg-[var(--accent-mint)] animate-pulse" />
            <span>New: AI-powered SEO &amp; WCAG 2.2 audits</span>
          </div>
        </div>

        {/* Hero heading */}
        <h1 className="text-4xl sm:text-5xl lg:text-7xl font-bold tracking-tight leading-tight text-white mb-6">
          <GradientText gradient="lavender-mint">Unified SEO</GradientText>{" "}
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-[var(--accent-gold)] via-[var(--accent-coral)] to-[var(--accent-lavender)]">
            Intelligence Platform
          </span>
        </h1>

        {/* Subheading */}
        <p className="text-lg sm:text-xl text-[var(--text-secondary)] max-w-2xl mx-auto mb-10 leading-relaxed">
          Unified SEO, AEO, GEO &amp; WCAG 2.2 audit engine. Crawl any website,
          get human-readable findings, download executive PDF reports, and track
          drift over time — all in one command center.
        </p>

        {/* Primary CTA */}
        <div className="flex flex-col sm:flex-row items-center justify-center gap-4 mb-12">
          <div className="relative group">
            <input
              id="audit-url"
              type="url"
              placeholder="https://example.com"
              className="w-full sm:w-[400px] min-h-[52px] rounded-full border border-[var(--border-subtle)] bg-white/5 px-4 pr-16 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)] transition-colors"
            />
            <GlassButton
              variant="primary"
              onClick={() => {
                const url = document.getElementById("audit-url") as HTMLInputElement | null;
                if (url?.value) {
                  window.location.href = `/audits/new?url=${encodeURIComponent(url.value)}`;
                } else {
                  url?.focus();
                }
              }}
              className="absolute right-1 top-1 bottom-1 px-6"
            >
              Start Audit
            </GlassButton>
          </div>
          <p className="text-xs text-[var(--text-secondary)] mt-2 sm:mt-0">
            Free trial: 3 audits • No credit card required
          </p>
        </div>

        {/* Trust indicators */}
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
  );
}

export function PillarCard({
  icon,
  title,
  description,
  color,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  color: "lavender" | "mint" | "gold" | "coral";
}) {
  const colorClasses: Record<string, string> = {
    lavender: "bg-[var(--accent-lavender)]/10 text-[var(--accent-lavender)] border-[var(--accent-lavender)]/30",
    mint: "bg-[var(--accent-mint)]/10 text-[var(--accent-mint)] border-[var(--accent-mint)]/30",
    gold: "bg-[var(--accent-gold)]/10 text-[var(--accent-gold)] border-[var(--accent-gold)]/30",
    coral: "bg-[var(--accent-coral)]/10 text-[var(--accent-coral)] border-[var(--accent-coral)]/30",
  };

  return (
    <GlassCard className="p-6 hover:border-[var(--accent-lavender)]/50 transition-all group">
      <div className="w-12 h-12 rounded-lg flex items-center justify-center mb-4 ${colorClasses[color] || colorClasses.lavender}">
        {icon}
      </div>
      <h3 className="text-lg font-semibold text-white mb-2">{title}</h3>
      <p className="text-sm text-[var(--text-secondary)] leading-relaxed">{description}</p>
    </GlassCard>
  );
}

export function ReportCard({
  icon,
  title,
  description,
  stat,
  statLabel,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  stat: string;
  statLabel: string;
}) {
  return (
    <GlassCard className="p-6 space-y-4">
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--surface-glass-3)] border border-[var(--border-subtle)]">
          {icon}
        </div>
        <div className="flex-1">
          <h3 className="text-lg font-semibold text-white">{title}</h3>
          <p className="text-sm text-[var(--text-secondary)]">{description}</p>
        </div>
      </div>
      <div className="flex items-center justify-between pt-4 border-t border-[var(--border-subtle)]">
        <div className="text-right">
          <div className="text-xl font-bold text-white">{stat}</div>
          <div className="text-xs text-[var(--text-secondary)]">{statLabel}</div>
        </div>
        <Link href="/reports" className="text-xs font-medium text-[var(--accent-lavender)] hover:text-[var(--accent-lavender-hover)] underline-offset-2">
          View report →
        </Link>
      </div>
    </GlassCard>
  );
}