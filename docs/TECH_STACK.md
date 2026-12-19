# Tech Stack Specification (`TECH_STACK.md`)

> Verified compatible with local environment: Python 3.15.2 (targeting 3.12+ idioms), Node v26.13.1, npm 11.20.0, SQLite 3.51.0.

## Backend (Audit Engine & REST/SSE API)
| Layer | Technology | Version / Notes | Why |
|---|---|---|---|
| Language | Python | `>=3.12` (tested on 3.12–3.15) | Matches `claude-seo` ecosystem; strong HTML/ML/data tooling |
| Web Framework | FastAPI + Uvicorn | `>=0.115` | Native async, OpenAPI schema generation, SSE streaming |
| Validation / DTOs | Pydantic | `v2` | Strict schema enforcement for `audit-data.json` & APIs |
| ORM & Migrations | SQLAlchemy 2.0 + Alembic | `>=2.0` | Works cleanly on SQLite locally and PostgreSQL in prod |
| HTTP Client | `httpx` | `>=0.27` | Async HTTP/2, custom DNS/IP pinning transport for SSRF guard |
| HTML / XML Parsing | `beautifulsoup4` + `lxml` | Latest | Fast fault-tolerant DOM & XML sitemap parsing |
| Headless Browser | `playwright` (Chromium) | Latest | JS rendering (`js_gap`), Accessibility Tree, computed WCAG contrast/bounds, screenshots |
| Crypto / Security | `cryptography` (Fernet/AES-GCM), `argon2-cffi`, `PyJWT` | Latest | Encrypted Google OAuth tokens & secure auth |
| Google APIs | `google-auth`, `google-api-python-client`, `google-analytics-data` (or direct REST via `httpx`) | Latest | GSC, GA4 Data API v1beta, PSI v5, CrUX |
| Exports | `weasyprint` / Playwright PDF, `openpyxl`, `jinja2` | Latest | A4 PDF, XLSX workbooks, Interactive HTML workbench |
| Linting / Types / Tests | `ruff`, `mypy`, `pytest`, `pytest-asyncio`, `pytest-cov`, `respx` | Latest | Mandatory per-module unit & integration gates |

## Frontend (Web Platform)
| Layer | Technology | Version / Notes | Why |
|---|---|---|---|
| Framework | Next.js (App Router) + React | `15.x` / `19.x` | SSR/SSG, fast routing, clean server/client boundary |
| Language | TypeScript | `strict: true` | End-to-end type safety with OpenAPI types |
| Styling | Tailwind CSS + CSS Custom Properties | `v4` | Exact Poe/Echo dark-glass tokens + zero rogue values |
| Icons | `lucide-react` | Latest | Consistent single-family outline iconography (16/20/24px) |
| Data Viz | Custom SVG + `recharts` | Latest | Score rings, 2x2 Effort/Impact matrix, GSC/GA4 dual-axis charts |
| Testing | `vitest`, `@testing-library/react`, `vitest-axe` / `@axe-core/react`, `playwright` | Latest | Unit, component, WCAG self-audit, and E2E verification |

## Infrastructure & GitHub CI
- **Database**: SQLite (`echo_seo.db` in WAL mode) for zero-setup local dev; PostgreSQL 16+ via `DATABASE_URL` in production.
- **Background Jobs**: Asyncio SQLite-backed job queue (`audit_jobs` table) with clean worker interface.
- **CI/CD**: GitHub Actions on `github.com/jayesh5103/echo-seo` running backend (`ruff`, `mypy`, `pytest`) + frontend (`eslint`, `tsc`, `vitest`, `next build`).
