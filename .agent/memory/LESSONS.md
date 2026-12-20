# EchoSEO Engineering & Design Lessons (`LESSONS.md`)

> Record non-obvious bugs, design decisions, and corrections here immediately so future sessions and agents never repeat mistakes.

## 2026-12-19 — Phase 0 Planning
- **Python 3.12 vs 3.15 Wheel Support**: Local Python 3.15.2 (and `cryptography>=49.0.0` on x86_64 macOS) triggered source Rust builds without system OpenSSL `pkg-config`. Using `/usr/local/bin/python3.12` with upgraded `pip` (`26.3.1`) and pinning `cryptography>=44.0.0,<49.0.0` resolves prebuilt `48.0.1` `macosx_10_9_universal2` wheels cleanly.
- **Vitest + React Testing Library Cleanup**: `vitest` without `globals: true` requires explicit `afterEach(() => cleanup())` in `vitest.setup.ts`; otherwise multiple `render()` calls leave duplicate `<main>` landmarks that fail `axe-core`'s `landmark-no-duplicate-main` rule.
- **No Local Postgres**: `psql` is not installed locally while `sqlite3 3.51.0` is available. Use SQLAlchemy 2.0 with SQLite WAL as default dev DB and clean `DATABASE_URL` switch for PostgreSQL.
- **GSC & GEO Honesty Rules**:
  - Never conflate `GPTBot` (training) with `OAI-SearchBot` (ChatGPT Search citability), or `Google-Extended` (training/grounding) with `Googlebot` (Search/AI Overviews).
  - Never score `FAQPage` as a Google SERP opportunity (retired May 7, 2026) or reference `FID` (replaced by `INP`).
  - Never fabricate numeric search volumes or keyword difficulties when GSC/paid APIs are absent (`null` only).
- **WCAG Contrast Math**: Always alpha-blend translucent foreground/background colors against parent backgrounds before computing relative luminance; naive hex-only checks misreport dark-glass UIs.

## 2026-12-20 — Phase 2 (4-Pillar Audit Engines & Pipeline)
- **WAF Honesty Gate Condition**: Cloudflare/WAF `403` challenges include non-empty challenge HTML (`raw_html`), so checking `home_render.waf_suspected and not home_render.raw_html.strip()` silently bypassed the WAF halt. Check `home_render.waf_suspected` directly so blocked targets immediately stop with `blocked_by_waf` and `null` scores.
- **Hreflang Return-Tag Reciprocity**: Exclude `x-default` entries when verifying reciprocal language return links between localized pages; otherwise a page declaring `x-default` back to the primary URL masks missing `hreflang="en"` return tags.
- **Settings Attribute & Fetcher Headers**: `Settings` exposes `settings.artifacts_path` (computed property over `echo_artifacts_dir`), and `safe_fetch` accepts custom headers via `extra_headers=` rather than `headers=`.

## 2026-12-20 — Phase 3 (Google Integrations & Drift Monitoring)
- **Pydantic v2 `BaseModel.schema_json` Shadowing**: Naming a Pydantic v2 response field `schema_json` clashes with the deprecated `BaseModel.schema_json()` classmethod under strict `mypy`. Use `structured_data_json: ... = Field(validation_alias="schema_json", serialization_alias="schema_json")` with `populate_by_name=True` to keep clean SQLAlchemy ORM attribute reads and identical JSON wire keys with zero warnings or mypy errors.
- **`httpx.AsyncClient(params=...)` List Typing**: `mypy --strict` treats `list` as invariant, so annotate query parameter lists passed to `httpx.AsyncClient.get` as `list[tuple[str, str | int | float | bool | None]]`.

## 2026-12-20 — Phase 4 (Blog Studio, Exporters & Poe/Echo UI)
- **Next.js 15 Client Component Params in Vitest**: Using `useParams<{ id: string }>()` instead of `use(params)` avoids React Suspense hanging on inline promises during `vitest` jsdom renders.
- **Heading Order Self-Dogfooding (`axe-core`)**: Running `axe-core` across every App Router page caught a skipped heading level (`h1` -> `h3`) on `AuditExplorerPage`; switching finding card headings to `<h2>` restored strict sequential outline compliance.
- **Safe `localStorage` Access**: Guard `window.localStorage?.getItem` as a function check so Node/jsdom test environments without storage origins never throw `Cannot read properties of undefined`.
