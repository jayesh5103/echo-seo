# EchoSEO — Unified SEO, AEO, GEO & WCAG 2.2 Intelligence Platform

> **Status:** Phase 0 — Planning, Architecture & Memory Foundation Complete (Pre-Implementation)
> **GitHub Owner:** [`jayesh5103`](https://github.com/jayesh5103)
> **Design Inspiration:** *Poe. – Hero header for Echo* (Tran Mau Tri Tam) + *Steve Jobs / Jony Ive Design Audit Philosophy*
> **Domain Engine Heritage:** Synthesized and expanded from `AgriciDaniel/claude-seo` + dedicated AEO & WCAG 2.2 AA/AAA engines

---

## What EchoSEO Is

**EchoSEO** is a full-stack web platform and audit engine that unifies four search & accessibility disciplines for **websites, blogs, e-commerce stores, and local businesses**:

1. **SEO (Classic Search)** — Technical crawlability, indexability, Core Web Vitals (LCP, **INP**, CLS), Schema.org JSON-LD validation/generation, sitemaps, JS rendering (CSR vs SSR), hreflang, drift monitoring, and backlinks.
2. **AEO (Answer Engine Optimization)** — Featured Snippet formatting, People Also Ask (PAA) coverage, direct-answer blocks, Search Experience Optimization (SXO) page-type matching, and Knowledge Graph / entity disambiguation.
3. **GEO (Generative Engine Optimization & Agent Readiness)** — AI search citability (Google AI Overviews, AI Mode, ChatGPT Search, Perplexity, Claude), AI crawler `robots.txt` matrix (`OAI-SearchBot` vs `GPTBot`, `Claude-SearchBot` vs `ClaudeBot`, `Google-Extended` vs `Googlebot`), `llms.txt`, RSL 1.0, Markdown delivery, and WebMCP / Lighthouse Agentic Browsing readiness.
4. **WCAG 2.2 Accessibility (Level A / AA / AAA)** — Automated POUR auditing: color contrast, keyboard focus order, touch target sizing (`24x24px` AA / `48x48px`), ARIA landmarks/roles, alt-text taxonomy, form labels, and reduced-motion compliance.

Plus **native Google Search Console (GSC)**, **Google Analytics 4 (GA4)**, **PageSpeed Insights v5**, and **CrUX 25-week history** integrations, alongside a **Blog & Content Hub** for keyword clustering, content briefs, E-E-A-T scoring, AI-phrasing/watermark cleanup, and pre-publish validation.

---

## Documentation & Memory Map

### For Any Agent Resuming Work (Start Here!)
1. **[AGENTS.md](./AGENTS.md)** — Canonical rules, architecture overview, coding/testing standards, UI philosophy, and security constraints (mirrored by [CLAUDE.md](./CLAUDE.md)).
2. **[.agent/memory/STATE.json](./.agent/memory/STATE.json)** — Machine-readable checkpoint: active phase, completed/pending modules, test counts, and exact next step.
3. **[.agent/memory/PROGRESS.md](./.agent/memory/PROGRESS.md)** — Human-readable checklist across all phases & modules (also synced to [progress.txt](./progress.txt)).
4. **[.agent/memory/CONTEXT.md](./.agent/memory/CONTEXT.md)** — Architectural decisions, domain rules, and reference repo takeaways.
5. **[.agent/memory/LESSONS.md](./.agent/memory/LESSONS.md)** — Decision rationale and pitfalls to avoid (mirrored to [LESSONS.md](./LESSONS.md)).
6. **[.agent/memory/HANDOFF.md](./.agent/memory/HANDOFF.md)** — Crash/interruption recovery and multi-agent handoff protocol.

### Planning & Engineering Specifications (`docs/`)
| Document | Purpose |
|---|---|
| [docs/01-PROJECT-SCOPE.md](./docs/01-PROJECT-SCOPE.md) | Vision, in-scope/out-of-scope boundaries, target personas, deliverables, and phased milestones |
| [docs/02-PRD.md](./docs/02-PRD.md) | Product Requirements Document: features, epics, user stories, acceptance criteria, honest-reporting rules |
| [docs/03-SRS.md](./docs/03-SRS.md) | Software Requirements Specification: functional & non-functional requirements, API contracts, security/SSRF rules |
| [docs/04-ARCHITECTURE.md](./docs/04-ARCHITECTURE.md) | System architecture, backend/frontend module breakdown, job pipeline, OAuth2 vault, deployment topology |
| [docs/TECH_STACK.md](./docs/TECH_STACK.md) | Exact stack versions, dependencies, rationale, and local runtime constraints |
| [docs/05-ER-DIAGRAM.md](./docs/05-ER-DIAGRAM.md) | Entity-Relationship Diagram in **Chen (Chain) Notation** + Crow's Foot Mermaid ER diagram |
| [docs/06-DB-DICTIONARY.md](./docs/06-DB-DICTIONARY.md) | Complete database dictionary: every table, column, type, constraint, index, JSON schema, and retention policy |
| [docs/07-USER-FLOWS.md](./docs/07-USER-FLOWS.md) | End-to-end user journeys, screen inventory, and state transitions (also referenced as `docs/APP_FLOW.md`) |
| [docs/08-DESIGN-SYSTEM.md](./docs/08-DESIGN-SYSTEM.md) | Poe/Echo dark-glass visual system + Jobs/Ive Design Audit rules (`DESIGN_SYSTEM.md` & `FRONTEND_GUIDELINES.md`) |
| [docs/09-TESTING-AND-GITHUB-WORKFLOW.md](./docs/09-TESTING-AND-GITHUB-WORKFLOW.md) | Per-module/function testing protocol, coverage gates, CI pipeline, and `jayesh5103` GitHub workflow |
