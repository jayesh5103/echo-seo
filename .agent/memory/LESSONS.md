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
