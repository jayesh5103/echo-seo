import React from "react";

export default function HomePage() {
  return (
    <main className="min-h-screen flex items-center justify-center p-4 sm:p-8 bg-[radial-gradient(circle_at_15%_15%,rgba(43,108,176,0.45),transparent_42%),radial-gradient(circle_at_85%_85%,rgba(234,88,12,0.42),transparent_48%),var(--surface-canvas)]">
      <section
        aria-labelledby="hero-heading"
        className="w-full max-w-6xl rounded-[20px] border border-white/12 bg-[#17131d]/95 p-6 sm:p-10 shadow-2xl backdrop-blur-xl"
      >
        <header className="flex flex-wrap items-center justify-between gap-4 pb-10">
          <div className="flex items-center gap-3">
            <span
              aria-hidden="true"
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--accent-lavender)] text-[var(--accent-lavender-text)] font-bold"
            >
              oo
            </span>
            <span className="text-xl font-bold tracking-tight text-white">EchoSEO.</span>
          </div>
          <nav aria-label="Primary navigation" className="hidden md:flex items-center gap-7 text-sm text-[var(--text-secondary)]">
            <a href="#pillars" className="hover:text-white transition-colors">Pillars</a>
            <a href="#telemetry" className="hover:text-white transition-colors">GSC &amp; GA4</a>
            <a href="#wcag" className="hover:text-white transition-colors">WCAG 2.2</a>
          </nav>
          <a
            href="/workspace"
            className="inline-flex min-h-[44px] items-center rounded-full border border-white/15 bg-white/5 px-5 text-sm font-medium text-white hover:bg-white/10 transition-colors"
          >
            Open Workspace
          </a>
        </header>

        <div className="grid gap-10 lg:grid-cols-12 items-center">
          <div className="lg:col-span-6 space-y-6">
            <h1
              id="hero-heading"
              className="text-4xl sm:text-6xl font-bold tracking-tight leading-[1.05] text-white"
            >
              Search &amp; AI
              <br />
              <span className="bg-gradient-to-r from-[#f5b7d4] to-[#c88bff] bg-clip-text text-transparent">
                SuperIntelligence
              </span>
            </h1>
            <p className="max-w-lg text-base leading-relaxed text-[var(--text-secondary)]">
              Audit SEO, AEO, GEO, and WCAG 2.2 in one unified command center—paired with live Google Search Console, GA4, and ready-to-paste fix kits.
            </p>
            <div className="flex flex-wrap items-center gap-5 pt-2">
              <a
                id="launch"
                href="/workspace"
                className="inline-flex min-h-[44px] items-center rounded-full bg-[var(--accent-lavender)] px-7 text-sm font-semibold text-[var(--accent-lavender-text)] hover:bg-[var(--accent-lavender-hover)] transition-colors"
              >
                Launch Audit
              </a>
              <span className="text-sm text-[var(--text-secondary)]">
                Websites · Blogs · Stores
              </span>
            </div>
          </div>

          <div className="lg:col-span-6 grid gap-4 sm:grid-cols-2">
            <div className="rounded-[18px] border border-white/12 bg-[var(--surface-glass-2)] p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
                  SEO + AEO
                </span>
                <span className="rounded-full bg-[var(--accent-gold)] px-2.5 py-0.5 text-xs font-bold text-[var(--accent-gold-text)]">
                  READY
                </span>
              </div>
              <p className="text-2xl font-bold tabular-nums text-white">9 Categories</p>
              <p className="text-xs text-[var(--text-secondary)]">Technical, Schema, INP &amp; SXO</p>
            </div>

            <div className="rounded-[18px] bg-[var(--accent-mint)] p-5 text-[var(--accent-mint-text)] space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider">
                  GEO + WCAG 2.2
                </span>
                <span className="rounded-full bg-black/15 px-2.5 py-0.5 text-xs font-bold">
                  POUR + AI
                </span>
              </div>
              <p className="text-2xl font-bold tabular-nums">17 AI Bots</p>
              <p className="text-xs font-medium">Contrast, Targets &amp; Citability</p>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
