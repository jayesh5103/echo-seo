# 04 — System Architecture: EchoSEO

## 1. High-Level Architecture

EchoSEO uses a **clean modular monorepo** with a **Next.js 15 TypeScript UI** communicating over typed REST + SSE endpoints with a **Python FastAPI Audit & Analytics Engine**, backed by **SQLite (local zero-config) / PostgreSQL (production)** via SQLAlchemy 2.0.

```mermaid
flowchart TB
    subgraph Client["Frontend — Next.js 15 (App Router, Poe/Echo Dark-Glass UI)"]
        UI_Dash["Command Center & Property Switcher"]
        UI_Audit["4-Pillar Audit Explorer (SEO / AEO / GEO / WCAG)"]
        UI_Google["GSC & GA4 Telemetry Hub"]
        UI_Blog["Blog & Content Optimization Studio"]
        UI_Drift["Drift Diff Viewer & Fix Kit Workbench"]
    end

    subgraph API["Backend API — FastAPI (Python 3.12+)"]
        Auth["Auth & Encrypted OAuth2 Vault (AES-256-GCM)"]
        Router_Props["/api/v1/properties"]
        Router_Audits["/api/v1/audits (REST + SSE Progress)"]
        Router_Google["/api/v1/google (OAuth, GSC, GA4, PSI, CrUX)"]
        Router_Blog["/api/v1/blog (Briefs, Clusters, Humanizer)"]
        Router_Drift["/api/v1/drift (Baselines & Diffs)"]
        Router_Export["/api/v1/exports (JSON, MD, HTML, PDF, XLSX, ZIP)"]
    end

    subgraph Core["Pure-Function & Guarded Engines"]
        Safety["SSRF & TLS Guard (url_safety + browser_proxy)"]
        Crawler["Stage 0 Corpus Crawler & Playwright Renderer"]
        SEO["SEO Engine (Tech, On-Page, Schema, Hreflang, CWV)"]
        AEO["AEO Engine (Direct Answers, PAA, SXO, Entities)"]
        GEO["GEO Engine (17 AI Bots, Citability, llms.txt, WebMCP)"]
        WCAG["WCAG 2.2 Engine (POUR: Contrast, ARIA, Focus, Targets)"]
        Scorer["10-Principle Synthesizer & Weighted Scorer"]
        DriftEng["Drift Snapshot & 17-Rule Diff Engine"]
        BlogEng["E-E-A-T + Watermark/AI-Phrase Humanizer"]
    end

    subgraph Data["Persistence & External Services"]
        DB[("SQLite / PostgreSQL\n(SQLAlchemy + Alembic)")]
        Artifacts["Local Object Store\n(Screenshots, Raw HTML, Fix Kits)"]
        GoogleAPIs["Google Cloud APIs\n(GSC, GA4, PSI v5, CrUX, Indexing)"]
        TargetWeb["Target Websites & Blogs\n(SSRF-Verified HTTP + Chromium)"]
    end

    Client <-->|"HTTPS JSON + SSE"| API
    Router_Audits --> Crawler
    Crawler --> Safety
    Safety --> TargetWeb
    Crawler --> SEO & AEO & GEO & WCAG
    SEO & AEO & GEO & WCAG --> Scorer
    Router_Google --> Auth
    Auth <--> DB
    Router_Google <--> GoogleAPIs
    Router_Blog --> BlogEng
    Router_Drift --> DriftEng
    API <--> DB
    Scorer --> Artifacts
    Router_Export --> Artifacts
```

---

## 2. Monorepo Directory Layout

```text
echo-seo/
├── AGENTS.md                       # Universal AI Agent & Memory entrypoint
├── CLAUDE.md                       # Pointer/mirror to AGENTS.md
├── README.md                       # Project overview & quickstart
├── progress.txt                    # Living build checklist (synced with .agent/memory/PROGRESS.md)
├── LESSONS.md                      # Living design & engineering lessons
├── .agent/
│   └── memory/
│       ├── STATE.json              # Machine-readable resume checkpoint
│       ├── CONTEXT.md              # Architecture & domain decisions
│       ├── PROGRESS.md             # Granular module/function/test tracker
│       ├── LESSONS.md              # Mistake & correction log
│       └── HANDOFF.md              # Interruption recovery & multi-agent protocol
├── .github/
│   └── workflows/
│       └── ci.yml                  # Pytest + Ruff + Mypy + Vitest + Typecheck + Playwright
├── docs/                           # Complete planning & design specifications
│   ├── 01-PROJECT-SCOPE.md
│   ├── 02-PRD.md
│   ├── 03-SRS.md
│   ├── 04-ARCHITECTURE.md
│   ├── TECH_STACK.md
│   ├── 05-ER-DIAGRAM.md
│   ├── 06-DB-DICTIONARY.md
│   ├── 07-USER-FLOWS.md
│   ├── 08-DESIGN-SYSTEM.md
│   └── 09-TESTING-AND-GITHUB-WORKFLOW.md
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/                    # DB migrations
│   ├── app/
│   │   ├── main.py                 # FastAPI app factory, CORS, exception redaction
│   │   ├── core/                   # config, security, crypto vault, url_safety, db
│   │   ├── models/                 # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/                # Pydantic v2 request/response/audit-envelope DTOs
│   │   ├── services/
│   │   │   ├── crawler/            # robots, sitemap, bfs_crawler, playwright_renderer
│   │   │   ├── engines/
│   │   │   │   ├── seo_engine.py
│   │   │   │   ├── schema_engine.py
│   │   │   │   ├── transport_engine.py
│   │   │   │   ├── aeo_engine.py
│   │   │   │   ├── geo_engine.py
│   │   │   │   ├── agentic_engine.py
│   │   │   │   ├── wcag_engine.py
│   │   │   │   ├── scorer.py
│   │   │   │   └── fix_kit_generator.py
│   │   │   ├── google/             # oauth, gsc_client, ga4_client, psi_client, crux_client
│   │   │   ├── blog/               # clusterer, brief_gen, eeat_scorer, humanizer
│   │   │   ├── drift/              # baseline_service, diff_engine
│   │   │   └── exports/            # json_validator, markdown_exp, html_workbench, pdf_exp, xlsx_exp
│   │   ├── workers/                # Async background audit job runner + queue
│   │   └── api/v1/                 # FastAPI routers
│   └── tests/                      # Unit + integration tests mirroring app/ 1:1
│       ├── fixtures/               # Deterministic HTML/JSON/GSC/GA4 mocks
│       ├── unit/
│       └── integration/
└── frontend/
    ├── package.json
    ├── next.config.ts
    ├── tailwind.config.ts
    ├── src/
    │   ├── app/                    # Next.js App Router pages
    │   ├── components/
    │   │   ├── ui/                 # Poe/Echo primitives (GlassCard, PillButton, Badge, Skeleton)
    │   │   ├── layout/             # AmbientBackdrop, TopNav, PropertySwitcher
    │   │   ├── audit/              # ScoreRing, PillarCards, FindingsTable, FixKitDrawer
    │   │   ├── google/             # GSCPerformanceChart, QuickWinsTable, GA4AIChannelCard
    │   │   ├── blog/               # BriefBuilder, HumanizerDiff, PrePublishGate
    │   │   └── drift/              # SnapshotTimeline, RegressionDiff
    │   ├── lib/                    # Typed API client, formatters, null-safe metric helpers
    │   └── styles/                 # tokens.css (Poe/Echo design tokens)
    └── tests/                      # Vitest + Testing Library + axe-core + Playwright E2E
```

---

## 3. Audit Execution Pipeline (Stage 0 -> Synthesis)

1. **Preflight & Safety (`url_safety.py`)**: Normalize URL, resolve DNS, reject private/loopback/metadata IPs, verify reachability.
2. **Stage 0 Shared Corpus**:
   - Fetch `robots.txt`, discover sitemaps (`sitemap_discovery`).
   - Render homepage once (raw HTTP + Playwright desktop `1440x900` & mobile `375x812` + accessibility tree + computed styles for WCAG contrast/touch targets + ATF screenshots).
   - Run bounded BFS crawl (`bfs_crawler`) across internal pages up to `max_pages`.
   - If WAF/challenge detected, halt gracefully (`blocked_by_waf`) and record partial bounds.
3. **Parallel Pillar Evaluation (`asyncio.gather`)**:
   - `seo_engine` + `schema_engine` + `transport_engine`
   - `aeo_engine`
   - `geo_engine` + `agentic_engine`
   - `wcag_engine`
   - *(Conditional)* `google_connector` (if GSC/GA4/PSI credentials exist for the property)
   - *(Conditional)* `drift_engine` (if prior baseline exists)
4. **Synthesis & Honesty Validation (`scorer.py` + `json_validator.py`)**:
   - Compute weighted 0–100 scores (renormalizing weights if any category is unverified).
   - Enrich every finding with `severity`, `effort`, `surface`, `evidence`, `recommendation`, `unblocks`, `verify_check`.
   - Enforce strict `null` precision (no fake volumes/ranks).
   - Persist normalized relational rows + `audit_data` JSON snapshot + Fix Kit files.
5. **Stream Completion via SSE**: Frontend updates progress steps live (`Preflight -> Crawling -> Auditing 4 Pillars -> Correlating Google Data -> Generating Fix Kit -> Complete`).

---

## 4. Security & Privacy Architecture
- **Encrypted Secret Vault**: OAuth refresh tokens & service account JSON stored encrypted in `google_connections.encrypted_credentials` using `ECHO_MASTER_KEY` (AES-256-GCM).
- **SSRF & DNS Rebinding Protection**: Custom `httpx` transport hook + Playwright request interceptor (`browser_proxy`) validating every resolved IP before socket connect.
- **Untrusted Content Isolation**: Fetched HTML, `llms.txt`, and external SERP strings are strictly escaped/sanitized before storage or UI rendering (XSS-safe).
- **Secret Redaction**: Middleware and logger filter scrub `ya29.*`, `1//*`, `GOCSPX-*`, `AIza*`, and `Bearer *` tokens automatically.
