# Long-Term Architectural & Domain Context (`CONTEXT.md`)

> Last Updated: 2026-12-20 | Phase: 2 Complete | Root: `/Users/mac/Jayesh/echo-seo`

## 1. Source Inspirations & How They Map to EchoSEO

### A. Reference Repo 1: `AgriciDaniel/claude-seo` (v3.0.0)
- **What we adopt**:
  - Stage 0 fetch-once corpus sharing (`homepage.html`, `robots.txt`, `sitemap_discovery`, `crawl_site` bounded BFS).
  - SSRF-safe fetching (`url_safety.py`: private/loopback/metadata IP blocking, redirect hop checks, TLS always verified).
  - JS rendering delta (`js_gap` comparing raw HTTP vs Playwright rendered DOM for `title_changed`, `canonical_changed`, `meta_robots_changed`, word-count delta).
  - Security/transport check (`transport_check.py`: TLS expiry, SANs, HSTS, CSP, XFO, XCTO, Referrer-Policy, back-button hijacking).
  - Validated `audit-data.json` envelope + Ready-to-Paste Fix Kit + `TO CONFIRM` honesty gate + 10-principle synthesis (`evidence`, `unblocks`, `verify_check`, `leading_indicator`).
  - Google Auth Credential Tiers (Tier 0 API Key, Tier 1 OAuth/SA GSC, Tier 2 GA4, Tier 3 Ads), GSC quick-win detector (pos 4–10), CrUX 25-week history, GA4 AI Assistants channel tracking.
  - Drift monitoring (SQLite snapshots, normalized URL SHA-256 hash, 17 diff rules).
  - Deterministic draft humanizer (strips invisible Unicode watermarks while keeping emoji ZWJ, conservative cliché swaps).
- **What we expand / build new**:
  - Full **Web Platform** (FastAPI + Next.js 15) instead of terminal-only plugin.
  - Explicit **AEO Pillar** (40–60w direct-answer blocks, PAA alignment, snippet format fit, SXO page-type matching, entity `@id`/`sameAs` graph).
  - Full **WCAG 2.2 AA/AAA POUR Engine** (`claude-seo` explicitly lacked color contrast, heading order, and landmark checks in Lighthouse agentic/visual checks).
  - Persistent **multi-property GSC + GA4 correlation** (joining live clicks/sessions/conversions with SEO/AEO/GEO/WCAG scores per URL/blog post).

### B. Reference Repo 2: `devanshuDesai/agent-skills` (`design-audit`)
- Steve Jobs / Jony Ive simplicity philosophy.
- Tier 1 living files maintained in repo: `docs/08-DESIGN-SYSTEM.md` (`DESIGN_SYSTEM.md`), `docs/07-USER-FLOWS.md` (`APP_FLOW.md`), `docs/02-PRD.md`, `docs/TECH_STACK.md`, `progress.txt`, `LESSONS.md`.
- 15-dimension audit gate + Jobs Filter applied to every frontend screen before phase sign-off.

### C. Visual Design Template: *Poe. – Hero header for Echo* (Tran Mau Tri Tam)
- Inspected directly via screenshot.
- Core tokens: `#121016` / `#17131D` smoky dark glass, `1px rgba(255,255,255,0.12)` borders, `#C88BFF` lavender primary pill CTA, `#C6F3B7` mint highlight card & `PRO`/`PASS` badge, `#FFD269` gold badge, `#FFFFFF` + `#B0ABB8` text, SF Pro/Inter, angled hero card deck showcasing live scores & telemetry.

## 2. Local Environment Baseline (Observed 2026-12-19 / Updated 2026-12-20)
- Workspace Path: `/Users/mac/Jayesh/echo-seo`
- OS: macOS (`zsh`)
- Python: `/usr/local/bin/python3.12` (used for `backend/.venv` so `cryptography<49.0.0` installs via prebuilt universal2 wheels; system also has `3.15.2`)
- Node / npm: `v26.13.1` / `11.20.0`
- Database: `sqlite3 3.51.0` available locally (`psql` not installed locally -> SQLite WAL default with SQLAlchemy 2.0 PostgreSQL portability).
- GitHub CLI: `/Users/mac/Downloads/gh_2.108.0_macOS_amd64/bin/gh` configured as git credential helper; git user `ZuiGO <jayesh@zuigo.ai>`, target GitHub account `jayesh5103`.

## 3. Key Architectural Decisions Log
1. **ADR-001 (FastAPI + Next.js 15)**: Chosen for strict Python audit/HTML/Playwright power + modern React/Tailwind dark-glass UI.
2. **ADR-002 (SQLAlchemy 2.0 + SQLite WAL -> Postgres)**: Zero-friction local dev and single-command migration to production Postgres.
3. **ADR-003 (In-Process Async Job Queue)**: Avoids Redis requirement during local/MVP phase while maintaining clean worker abstraction via `audit_runs` table.
4. **ADR-004 (Pure-Function Engines)**: All scoring, WCAG contrast math, schema validation, AEO/GEO rules, and drift diffing accept parsed structs/HTML strings without needing live network in unit tests.
