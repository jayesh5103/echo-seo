# 02 — Product Requirements Document (PRD): EchoSEO

## 1. Product Vision
**EchoSEO** turns complex, fragmented SEO, Answer Engine Optimization (AEO), Generative Engine Optimization (GEO), Accessibility (WCAG 2.2), and Google telemetry (GSC + GA4) into one calm, high-clarity command center. Every finding shows **what was observed**, **why it matters**, **how to fix it (copy-paste ready)**, and **how to verify the fix worked**.

---

## 2. Core Epics & Feature Requirements

### Epic 1: Property & Asset Management (Websites, Blogs, Stores)
- **F1.1 Add & Classify Property**: User enters root URL (`https://example.com` or `https://blog.example.com`). System validates URL (SSRF-safe), detects business/asset type (`SaaS`, `Blog/Publisher`, `E-commerce`, `Local`, `Agency`), and allows manual override.
- **F1.2 Blog & Section Sub-scopes**: Support tracking a primary domain plus dedicated blog prefixes (e.g., `/blog`, `blog.domain.com`) so blog posts can be audited, clustered, and tracked against GA4/GSC separately.
- **F1.3 Multi-Property Switcher**: Instant workspace switcher in top bar showing each site's latest Overall Score and 4 pillar pills (SEO / AEO / GEO / WCAG).

### Epic 2: Unified 4-Pillar Audit Engine
- **F2.1 Crawl & Render Pipeline (Stage 0 Shared Corpus)**:
  - Single-pass fetch of homepage (raw HTTP + Playwright rendered DOM + accessibility tree + desktop/mobile ATF screenshots), `robots.txt`, and XML sitemaps.
  - Bounded BFS crawl (configurable `max_pages` 1–500, `max_depth` 1–5, default 50/3 for quick, 100/4 for full).
  - Anti-bot honesty gate: If `403`/`429` challenge is hit, abort parallel requests immediately and surface `"Partial/Blocked — Crawler Protection Detected"` without scoring missing data as `0`.
- **F2.2 SEO Audit Pillar (Classic Search)**:
  - **Technical (9 areas)**: Robots.txt directives, XML sitemap discovery/validation, canonical conflicts, status codes & redirect chains (max 1 hop), URL hygiene, HTTPS/TLS cert expiry & security headers (HSTS, CSP, XFO, XCTO, Referrer-Policy), mobile parity, Core Web Vitals (**LCP <= 2.5s, INP <= 200ms, CLS <= 0.1** — FID strictly excluded), JS rendering gap (`js_gap`: title/canonical/noindex/word-count delta between raw HTML and rendered DOM).
  - **On-Page & Images**: Title/meta lengths, H1 uniqueness, internal/external link health, broken links, content-image vs control-image vs decorative-image alt audit, WebP/AVIF & `srcset` & `width`/`height` CLS checks.
  - **Structured Data (JSON-LD)**: Extract `@graph` and standalone blocks, validate required fields, flag deprecated types (HowTo, SpecialAnnouncement, CourseInfo, ClaimReview, VehicleListing, Practice Problem), treat `FAQPage` as Info (retired May 7, 2026 for Google rich results), warn on self-serving local/org reviews, generate verified JSON-LD.
  - **International (`hreflang`)**: Validate bidirectional return tags, `x-default`, valid ISO 639-1 / ISO 3166-1 codes.
- **F2.3 AEO Audit Pillar (Answer Engine Optimization)**:
  - **Direct Answer Readiness**: Score presence of 40–60 word self-contained answer blocks directly below question headings (`How`, `What`, `Why`, `vs`, `Cost`).
  - **Snippet Format Fit**: Detect structured lists (`ol`/`ul`) for procedural queries and `<table>` elements for comparisons.
  - **SXO & Intent Alignment**: Classify page type (`Blog`, `Product`, `Comparison`, `Tool`, `Landing`, `Docs`) and detect SERP-intent mismatch.
  - **Entity Disambiguation**: Verify `Organization`/`Person`/`WebSite` JSON-LD `@id` linking and `sameAs` authoritative profiles.
- **F2.4 GEO Audit Pillar (Generative Engine Optimization & Agent Readiness)**:
  - **AI Crawler Policy Matrix**: Parse `robots.txt` per specific bot and report **separately**:
    - *Search Citability*: `OAI-SearchBot` (ChatGPT Search), `Claude-SearchBot` (Claude Search), `PerplexityBot`, `Googlebot` (AI Overviews/AI Mode), `Applebot`.
    - *Model Training*: `GPTBot`, `ClaudeBot`, `Google-Extended`, `Applebot-Extended`, `CCBot`, `Bytespider`.
    - *User-Triggered Fetchers*: `ChatGPT-User`, `Claude-User`, `Perplexity-User`, `Google-Agent`, `Google-GeminiNotebook`.
  - **Citability & Provenance Score**: Top-30% answer density, primary source citations, author byline & credentials, `datePublished`/`dateModified` recency, SSR visibility (no JS-gated core prose).
  - **Discovery & Agentic Standards**: Check `/llms.txt` (reported strictly as informational/non-Google-ranking), `Content-Signal` directives, Markdown negotiation (`Accept: text/markdown`), `/.well-known/ard.json`, `ai-catalog.json`, `RSL 1.0`, WebMCP `modelContext` tools, and Lighthouse `AGENTIC_BROWSING` (`X/N` fraction, never converted to %).
  - **Off-Site Entity Consistency**: Track brand/author profiles (GitHub, LinkedIn, YouTube, Wikipedia/Wikidata, Reddit, GBP) for name & fact contradictions.
- **F2.5 WCAG 2.2 Accessibility Pillar (A / AA / AAA)**:
  - **Perceivable**: Foreground/background contrast checker (AA `4.5:1` normal / `3:1` large; AAA `7:1` / `4.5:1`), alt text classification, heading order (`h1` -> `h2` -> `h3` with zero skipped levels), captions/tracks on `<video>`/`<audio>`, viewport zoom not disabled (`user-scalable=no` flagged), mobile horizontal overflow check.
  - **Operable**: Keyboard focusable interactive elements, `<div onclick>` / `<span onclick>` anti-pattern detection, skip link presence, visible focus ring check, WCAG 2.2 AA target size (`>= 24x24 CSS px`) + comfortable `44x44px` advisory, `prefers-reduced-motion` media query detection, back-button hijack check (`pushState` abuse).
  - **Understandable**: `<html lang="...">` valid BCP-47 tag, form `<input>`/`<select>`/`<textarea>` accessible label association (`<label for>`, implicit `<label>`, `aria-label`, `aria-labelledby`), `aria-invalid`/`aria-describedby` error hints.
  - **Robust**: Valid ARIA roles, no duplicate DOM `id`s, accessibility tree snapshot audit (unnamed interactive controls = P0/Critical).

### Epic 3: Google Search Console (GSC) & Google Analytics 4 (GA4) Integration
- **F3.1 Seamless Connection**:
  - One-click **Connect Google Account (OAuth 2.0 PKCE)** requesting read-only least-privilege scopes (`webmasters.readonly` + `analytics.readonly`), with optional **Service Account JSON** upload for headless/server deployments.
  - Explicit **Credential Tier Indicator**: Tier 0 (API Key: PSI/CrUX), Tier 1 (+GSC), Tier 2 (+GA4).
- **F3.2 GSC Command Center**:
  - List verified GSC properties (`sc-domain:` and URL-prefix) and map to EchoSEO properties.
  - Search Performance view (7d / 28d / 90d / 16m): Clicks, Impressions, CTR, Average Position, Device & Country splits.
  - **Quick-Win Opportunities**: Auto-detect queries ranking positions `4.0–10.0` with high impressions and below-average CTR.
  - **URL Inspection & Sitemaps**: Check real Google indexation verdict, canonical selected by Google vs declared canonical, robots state, and sitemap error counts.
  - **Honesty Caveats**: Display non-dismissible info banner when viewing impression/CTR/position data spanning `2025-05-13` to `2026-04-27` (GSC logging anomaly) and explain AI Mode inclusion in standard Web totals.
- **F3.3 GA4 Command Center**:
  - List GA4 properties and map to EchoSEO properties.
  - Organic Search & **AI Assistants** (`medium=ai-assistant`: ChatGPT, Gemini, Claude, Deepseek, Copilot, Grok) traffic trends.
  - **Blog & Landing Page Correlation Table**: Join URL-level GA4 sessions + engagement rate + conversions with GSC clicks/impressions AND EchoSEO's latest SEO/AEO/GEO/WCAG scores so users immediately see *high-traffic pages with poor WCAG or GEO scores*!

### Epic 4: Blog & Content Intelligence Studio
- **F4.1 Keyword Discovery & Semantic Clustering**: Extract seed terms from crawl + GSC queries, group by SERP overlap or semantic intent into Pillar + Spoke clusters.
- **F4.2 Content Brief Generator**: Produce target keywords, H2/H3 outline, PAA questions to answer, internal link targets, and recommended JSON-LD (`BlogPosting`/`Article`).
- **F4.3 Draft Optimizer & Pre-Publish Gate**:
  - Paste Markdown/HTML or URL of a blog post.
  - Run **Who / How / Why** E-E-A-T check, readability (Flesch-Kincaid advisory), AEO 40–60 word intro check, internal link check, and **Deterministic Humanizer** (strip invisible Unicode watermarks/zero-width chars & flag/replace cliché AI phrases).
  - Pre-publish checklist gate (title length, meta description, H1, alt text, JSON-LD valid, WCAG contrast/headings).

### Epic 5: Drift Monitoring & Ready-to-Paste Fix Kits
- **F5.1 SEO & WCAG Drift Baselines**: Save snapshots per URL or full site; run comparisons against baseline using deterministic diff rules (`Critical` e.g. accidental `noindex`, canonical hijack, status 5xx, schema deleted, WCAG contrast regression; `Warning` e.g. title changed, H1 changed, CWV >15% slower; `Info` e.g. HTML hash diff).
- **F5.2 Fix Kit Generator**: One-click copy or ZIP download containing validated `.jsonld`, `robots.txt` patch, `llms.txt` draft, `titles-descriptions.csv`, and WCAG code remediation snippets (`TO CONFIRM` honesty gate for unverified facts).
- **F5.3 Multi-Format Reports**: Interactive HTML Workbench, A4 Executive PDF, XLSX Workbook, and `audit-data.json`.

---

## 3. Scoring & Honesty Rules (Non-Negotiable)
1. **Overall Site Health Score (0–100)**:
   - Technical SEO: `20%`
   - Content & E-E-A-T: `18%`
   - On-Page & Images: `15%`
   - Schema / Structured Data: `10%`
   - Performance (CWV): `10%`
   - AEO & GEO Readiness: `12%`
   - WCAG 2.2 Accessibility: `15%`
   - *(If a category cannot be verified due to crawler gating or missing browser, omit from numerator and renormalize remaining weights to 100%—never score unmeasured categories as `0`.)*
2. **Strict Null Precision**: Unmeasured search volumes, difficulties, or ranks must remain `null` in API/JSON and display `—` with `"Connect GSC"` prompt in UI.
3. **Verify / Falsify on Every Recommendation**: Each actionable item includes `evidence`, `effort`, `surface` (`Codebase/CMS`, `Hosting/DNS`, `Off-Site`), `unblocks`, and `verify_check`.
