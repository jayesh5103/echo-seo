# EchoSEO Lessons Log (Synced with .agent/memory/LESSONS.md)

See [.agent/memory/LESSONS.md](./.agent/memory/LESSONS.md) for the canonical log.

- 2026-12-19: Python 3.12 (`/usr/local/bin/python3.12`) + `cryptography>=44.0.0,<49.0.0` provides prebuilt `48.0.1` macOS universal2 wheels without Rust/OpenSSL build tooling; `cryptography>=49` and Python 3.15 lacked prebuilt macOS x86_64/universal2 wheels.
- 2026-12-19: Add `afterEach(() => cleanup())` in `frontend/vitest.setup.ts` so `axe-core` tests never encounter stale `<main>` landmarks across renders.
- 2026-12-19: SQLite 3.51.0 is available locally (`psql` is not) -> SQLAlchemy 2.0 with SQLite WAL default + PostgreSQL `DATABASE_URL` portability.
- 2026-12-19: Maintain strict separation of AI search bots (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Googlebot`) vs training bots (`GPTBot`, `ClaudeBot`, `Google-Extended`).
- 2026-12-19: Always alpha-blend translucent colors before computing WCAG 2.2 luminance contrast.
- 2026-12-20: WAF `403` challenges return non-empty challenge HTML, so check `home_render.waf_suspected` directly (never gate on empty `raw_html`) to halt with `blocked_by_waf` and `null` scores.
- 2026-12-20: Exclude `x-default` when checking bidirectional hreflang return tags so fallback links do not mask missing language return links.
- 2026-12-20: `Settings` exposes `settings.artifacts_path` (not `artifacts_dir`), and `safe_fetch` accepts custom request headers via `extra_headers=`.
- 2026-12-20: Avoid naming Pydantic v2 response fields `schema_json` directly (shadows `BaseModel.schema_json`); use `validation_alias="schema_json"` + `serialization_alias="schema_json"` with `populate_by_name=True`.
- 2026-12-20: Use `useParams()` in Next.js 15 client routes (instead of `use(params)`) for clean Vitest rendering, and guard `window.localStorage?.getItem` as a function check in jsdom tests.
- 2026-12-20: `axe-core` page sweeps verified `h1` -> `h2` sequential headings across all App Router pages (`0` violations).
