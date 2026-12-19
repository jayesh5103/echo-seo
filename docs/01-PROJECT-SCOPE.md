# 01 — Project Scope: EchoSEO

## 1. Executive Summary
**EchoSEO** is a unified, self-hostable and SaaS-ready **SEO, AEO, GEO, and WCAG 2.2 Accessibility Intelligence Platform** built for website owners, bloggers, developers, and agencies. It combines deep automated crawling and multi-pillar scoring with live **Google Search Console (GSC)**, **Google Analytics 4 (GA4)**, **PageSpeed Insights (PSI)**, and **CrUX** telemetry—delivered through an effortless dark-glass interface inspired by *Poe. – Hero header for Echo* and governed by Steve Jobs / Jony Ive simplicity principles.

## 2. Strategic Pillars
| Pillar | Focus | Core Questions Answered |
|---|---|---|
| **SEO** (Search Engine Optimization) | Classic Google/Bing organic ranking | Can crawlers reach, render, index, and understand my site fast with valid Schema.org and zero drift? |
| **AEO** (Answer Engine Optimization) | Featured snippets, PAA, voice, SXO | Does each page match SERP intent, answer questions directly in 40–60 words, and expose clean entities? |
| **GEO** (Generative Engine Optimization) | AI Overviews, AI Mode, ChatGPT, Perplexity, Claude, Agentic Browsing | Are AI search bots allowed, is content self-contained and citable, are off-site brand entities consistent, and can browsing agents use the site? |
| **WCAG 2.2** (Web Accessibility) | Level A, AA, and AAA POUR compliance | Can every human (and assistive/agentic technology) perceive, operate, understand, and navigate every page? |

## 3. Target Users & Asset Types
### Personas
1. **Solo Site Owner / Developer (`jayesh5103`)**: Wants one dashboard for portfolio, SaaS, and blog properties with instant fixes and zero bloat.
2. **Content Creator / Blogger**: Needs keyword clustering, content briefs, E-E-A-T checks, AI-watermark/phrasing cleanup, and GSC+GA4 post performance tracking.
3. **SEO / Accessibility Consultant / Agency**: Needs white-label A4 PDF, interactive HTML workbench, XLSX exports, drift monitoring, and client property switching.

### Supported Property Types
- **Websites** (SaaS, Portfolio, Corporate, Agency)
- **Blogs & Publications** (Article/BlogPosting hubs, author E-E-A-T, topic clusters, RSS/sitemap freshness)
- **E-commerce Stores** (Product/Offer schema, faceted crawl traps, category parity)
- **Local Businesses** (LocalBusiness schema, NAP consistency, GBP signals)

## 4. In-Scope (Phased Delivery)

### Phase 1 — Core Platform & Unified Audit Engine (MVP)
- **Workspace & Auth**: Local user accounts + encrypted Google OAuth2 / Service Account credential vault.
- **Property Management**: Add websites or blogs, auto-detect business type (SaaS, Blog/Publisher, E-commerce, Local, Agency), link GSC & GA4 properties.
- **SSRF-Safe Crawler & Fetcher**: Bounded BFS crawler (`crawl_site.py` patterns, robots.txt parser, sitemap discovery, Playwright headless renderer for CSR vs SSR `js_gap` detection).
- **4-Pillar Audit Engine**:
  - **SEO Module**: Technical (9 categories), On-Page, Images, Sitemap, Schema.org validator/generator (2026 deprecation aware), Security/TLS headers (`transport_check`), Core Web Vitals (`LCP`, `INP`, `CLS`).
  - **AEO Module**: Direct-answer block scorer, PAA/question heading analyzer, SXO page-type alignment, entity/sameAs graph check.
  - **GEO Module**: 17-bot AI crawler matrix (training vs search vs user-triggered), Citability score, `llms.txt` & `Content-Signal` & Markdown delivery checks, WebMCP & Agentic UX tree check.
  - **WCAG 2.2 Module**: Full POUR engine (contrast ratios, ARIA roles/names, keyboard/focus checks, touch targets `24x24px` AA, alt-text taxonomy, form labels, heading order, `lang`, reduced motion).
- **Action Plan & Ready-to-Paste Fix Kit**: Prioritized findings (`Critical`, `High`, `Medium`, `Low`, `Info`), 10-principle synthesis metadata (`evidence`, `unblocks`, `verify_check`, `leading_indicator`), downloadable JSON-LD, `robots.txt`, `llms.txt`, and metadata CSV.

### Phase 2 — Google GSC, GA4, PSI/CrUX & Drift Monitoring
- **Google Search Console**: OAuth2 flow, property selector, Search Analytics dashboard (clicks, impressions, CTR, avg position, quick-win queries pos 4–10, 2025–2026 GSC logging caveat banner), URL Inspection API, Sitemap status.
- **Google Analytics 4**: Organic traffic trends, **AI Assistants** channel tracking (`ChatGPT, Gemini, Claude, Deepseek, Copilot, Grok`), top organic landing pages, blog post engagement correlation.
- **PageSpeed Insights v5 & CrUX**: Mobile + Desktop Lighthouse scores, 25-week CrUX history sparklines, Lighthouse `AGENTIC_BROWSING` fraction (`X/N`).
- **SEO & WCAG Drift Monitor**: Scheduled or manual snapshots stored in DB with 17+ diff rules (title/meta/canonical/noindex/schema/CWV/WCAG regressions) and visual diff viewer.

### Phase 3 — Blog & Content Studio + Exports + Polish
- **Blog & Content Hub**: Keyword discovery, SERP-overlap clustering, content brief generator, E-E-A-T & Who/How/Why evaluator, deterministic draft humanizer (strips zero-width watermarks & AI cliché swaps), pre-publish gate.
- **Multi-Format Exports**: A4 PDF report, Interactive HTML Workbench (copy buttons + severity filters), XLSX workbook, and full `audit-data.json` envelope.
- **Design Audit Pass**: Full 15-dimension `design-audit` + Jobs Filter sweep before release.

### Phase 4 — Optional Extensions (Post-MVP)
- Bing Webmaster & IndexNow one-click URL submission.
- Common Crawl backlink graph integration.
- Competitor side-by-side comparison snapshots.
- GitHub PR generator for `/seo publish` (commit optimized blog MDX/HTML + JSON-LD directly to a branch on `jayesh5103` repos).

## 5. Out-of-Scope (Explicit Boundaries)
- **No black-hat / WAF-bypass behavior**: Never spoof crawlers, bypass CAPTCHAs, or evade anti-bot protections. If a site blocks the crawler (`403`/`429`), stop and report honestly.
- **No fabricated metrics**: Never invent search volumes, keyword difficulties, or SERP ranks when GSC/paid APIs are disconnected (strict `null` rule).
- **No paid third-party scraping lock-in**: Core platform must work 100% free with user's own site + free Google APIs; DataForSEO/Firecrawl are strictly optional Phase 4 adapters.
- **No multi-tenant billing/Stripe in MVP**: Built first for `jayesh5103` personal/agency deployment with clean multi-user auth hooks for future SaaS expansion.

## 6. Success Criteria
1. Every module & public function passes unit/integration tests (`pytest` backend >= 90% coverage on core engines; `vitest` + Playwright frontend; `axe-core` WCAG AA zero violations on EchoSEO itself).
2. A full audit of any public URL or blog completes cleanly with verifiable evidence, honest limitations, and deployable fix files.
3. GSC & GA4 OAuth2 connects cleanly to real Google properties and correlates search clicks + organic sessions with SEO/AEO/GEO/WCAG scores.
4. Repository is cleanly maintained on `github.com/jayesh5103` with CI checks passing on every push.
