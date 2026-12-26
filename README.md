# EchoSEO — Unified SEO, AEO, GEO & WCAG 2.2 Intelligence Platform

> **Status:** All Core Phases Complete (Phases 1–6)  
> **GitHub Owner:** [`jayesh5103`](https://github.com/jayesh5103)  
> **Tech Stack:** FastAPI · SQLAlchemy 2.0 · Alembic · Playwright · Celery/Redis · Next.js 15 · TypeScript · Tailwind CSS · Recharts

---

## What EchoSEO Is

**EchoSEO** is a full-stack web intelligence platform and automated audit engine that unifies four disciplines for websites, blogs, e-commerce stores, and local businesses:

1. **SEO (Classic Search)** — Technical crawlability, indexability, Core Web Vitals (LCP, INP, CLS), Schema.org JSON-LD validation/generation, sitemaps, JS rendering (`js_gap` CSR vs SSR), hreflang, and 17-rule drift monitoring.
2. **AEO (Answer Engine Optimization)** — Featured snippet formatting, People Also Ask (PAA) coverage, direct-answer blocks, SXO page-type matching, and Knowledge Graph / entity disambiguation.
3. **GEO (Generative Engine Optimization & Agent Readiness)** — AI search citability, AI crawler `robots.txt` matrix (`OAI-SearchBot`, `GPTBot`, `ClaudeBot`, `Google-Extended`, etc.), `llms.txt`, and WebMCP / Agentic Browsing readiness.
4. **WCAG 2.2 Accessibility (Level A / AA / AAA)** — Automated POUR auditing: alpha-blended color contrast, alt-text taxonomy, heading/landmark structure, keyboard focus order, `24x24px` / `48x48px` touch targets, and form labels.

### Implemented Platform Modules
- **Bounded BFS Crawler & Playwright Renderer** with SSRF protection (`url_safety.py`), TLS/header inspection, and live SSE audit progress.
- **Google Integrations Vault** — OAuth2 PKCE + Service Account encryption (`AES-256-GCM`) for **Google Search Console (GSC)**, **GA4**, **PageSpeed Insights v5**, and **CrUX 25-week history**.
- **Human-Readable Dashboard & Executive Reports** — Plain-English issue library, Recharts KPI/trend/radar/donut charts, and multi-format exports (HTML, Markdown, A4 PDF, XLSX, Fix Kit ZIP).
- **Blog Studio & Content Gap Analysis** — Keyword clustering, content briefs, E-E-A-T scoring, and deterministic humanizer checks.
- **Growth Suites** — Competitor Intelligence, Local SEO (NAP consistency, citations, rankings), E-commerce Product Schema monitoring, Scheduled Monitoring & Alerts (Celery Beat), Webhooks/Integrations, and White-Label Client Portals.

---

## Quick Start

### 1. Environment Configuration
Copy the example environment file and configure your secrets:

```bash
cp .env.example .env
```

Key variables in `.env.example`:
- `ECHO_DATABASE_URL` / `ECHO_SYNC_DATABASE_URL` — SQLite (default for local dev) or PostgreSQL URLs
- `ECHO_MASTER_KEY` — 32-byte URL-safe base64 Fernet key (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`)
- `ECHO_JWT_SECRET` — Long random secret for JWT signing
- `NEXT_PUBLIC_API_BASE_URL` — Backend URL (default `http://localhost:8000`)
- Optional Google OAuth/API keys (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_API_KEY`)

### 2. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Run backend checks:
```bash
ruff check .
mypy app
pytest --cov=app --cov-report=term-missing
```

### 3. Frontend (Next.js 15)

```bash
cd frontend
npm ci
npm run dev
```

Run frontend checks:
```bash
npm run lint
npm run typecheck
npm run test
npm run build
```

---

## Engineering & Planning Documentation (`docs/`)

| Document | Purpose |
|---|---|
| [docs/01-PROJECT-SCOPE.md](./docs/01-PROJECT-SCOPE.md) | Vision, scope boundaries, personas, and milestones |
| [docs/02-PRD.md](./docs/02-PRD.md) | Product Requirements Document & acceptance criteria |
| [docs/03-SRS.md](./docs/03-SRS.md) | Software Requirements Specification & SSRF/security rules |
| [docs/04-ARCHITECTURE.md](./docs/04-ARCHITECTURE.md) | System architecture, job pipeline, and OAuth2 vault |
| [docs/TECH_STACK.md](./docs/TECH_STACK.md) | Exact stack versions, dependencies, and constraints |
| [docs/05-ER-DIAGRAM.md](./docs/05-ER-DIAGRAM.md) | Entity-Relationship diagrams |
| [docs/06-DB-DICTIONARY.md](./docs/06-DB-DICTIONARY.md) | Database dictionary, tables, constraints, and indexes |
| [docs/07-USER-FLOWS.md](./docs/07-USER-FLOWS.md) | End-to-end user journeys and screen inventory |
| [docs/08-DESIGN-SYSTEM.md](./docs/08-DESIGN-SYSTEM.md) | Visual design tokens and accessibility audit rules |
| [docs/09-TESTING-AND-GITHUB-WORKFLOW.md](./docs/09-TESTING-AND-GITHUB-WORKFLOW.md) | Testing protocol, coverage gates, and CI workflow |
