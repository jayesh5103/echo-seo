# 03 — Software Requirements Specification (SRS): EchoSEO

## 1. Purpose & Scope
This SRS defines the exact functional, interface, performance, security, and verification requirements for **EchoSEO**. All modules must satisfy these specifications and pass automated unit/integration tests before advancing to the next module.

---

## 2. Functional Requirements

### FR-1: Authentication & Credential Vault
- **FR-1.1**: System shall support local user registration/login (Argon2id/bcrypt password hashing, HTTP-only JWT/session cookies).
- **FR-1.2**: System shall encrypt all stored OAuth2 `access_token`, `refresh_token`, `client_secret`, Service Account JSON payloads, and API keys at rest using AES-256-GCM / Fernet derived from `ECHO_MASTER_KEY`.
- **FR-1.3**: System shall implement Google OAuth 2.0 Authorization Code flow with PKCE (`S256`), strict `state` CSRF validation, and HTTPS allowlist for Google OAuth endpoints (`accounts.google.com`, `oauth2.googleapis.com`).
- **FR-1.4**: Secrets/tokens shall NEVER appear in API responses, structured logs, exception strings, or exported reports (mandatory redaction filter).

### FR-2: SSRF-Safe Fetcher & Bounded Crawler
- **FR-2.1 (`url_safety`)**: Every outbound HTTP request and Playwright navigation MUST pass URL validation:
  - Allow only `http` and `https` schemes.
  - Resolve DNS and reject loopback (`127.0.0.0/8`, `::1`), private RFC1918 (`10/8`, `172.16/12`, `192.168/16`), link-local (`169.254/16`, `fe80::/10`), cloud metadata (`169.254.169.254`, `metadata.google.internal`), CGNAT, multicast, and reserved ranges.
  - Pin resolved IP or re-validate on every HTTP redirect hop (max 5 hops) to prevent DNS rebinding.
  - Always verify TLS certificates (`verify=True`; never disable SSL verification).
- **FR-2.2 (`crawler`)**:
  - Fetch and parse `robots.txt` (cache per crawl; treat `429`/`5xx` as `inconclusive`, never as `Allow: /`).
  - Discover sitemaps via `robots.txt` `Sitemap:` directives + standard `/sitemap.xml` / `/sitemap_index.xml` probes.
  - Execute bounded BFS crawl (`max_pages` default 50, hard ceiling 500; `max_depth` default 4; per-page timeout 15s; polite concurrency <= 3).
  - Detect WAF/anti-bot interstitials (`403`/`503` spikes, Cloudflare/captcha markers) and halt cleanly with `crawl_status = "blocked_by_waf"`.

### FR-3: Analysis Engines
- **FR-3.1 (`seo_engine`)**:
  - Parse HTML (`title`, `meta_description`, `canonical`, `meta_robots`, `h1–h6`, `hreflang`, `open_graph`, `twitter_cards`, `links`, `images`, `json-ld`, `microdata`, `rdfa`).
  - Compare raw HTTP HTML vs Playwright rendered DOM (`js_gap` detector: flag `title_changed`, `canonical_changed`, `meta_robots_changed`, `word_count_delta > 40%`, `schema_js_only`).
  - Inspect TLS certificate (issuer, SANs, days to expiry), HTTP->HTTPS & www/non-www single-hop redirect hygiene, and security headers (`HSTS`, `CSP`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`).
  - Validate JSON-LD against Schema.org rules and 2024–2026 deprecation ledger (`HowTo`, `SpecialAnnouncement`, `CourseInfo`, `ClaimReview`, `VehicleListing`, `PracticeProblem`; `FAQPage` = Info).
- **FR-3.2 (`aeo_engine`)**:
  - Detect question-based headings (`h2`/`h3` starting with `who/what/where/when/why/how/can/does/is/vs` or ending with `?`).
  - Measure following answer-block word count (optimal band 35–75 words), list/table presence, definition patterns (`X is ...`), and `QAPage`/`Speakable` schema.
  - Classify page type (`Blog`, `Product`, `Service`, `Comparison`, `Docs`, `Landing`, `Category`) for SXO alignment.
- **FR-3.3 (`geo_engine`)**:
  - Evaluate `robots.txt` per bot across 17 AI crawlers grouped strictly into `search_citability`, `model_training`, and `user_triggered`.
  - Compute heuristic Citability Score (0–100): top-30% answer block density, factual/citation density, author/date signals, SSR availability.
  - Inspect `/llms.txt` (informational only, 0 weight), `Content-Signal`, `Vary: Accept` Markdown negotiation, `/.well-known/ard.json`, `ai-catalog.json`, RSL 1.0 `<link rel="license">` / headers, and `navigator.modelContext` / `document.modelContext` WebMCP registrations.
- **FR-3.4 (`wcag_engine`)**:
  - Run automated **WCAG 2.2 Level A, AA, AAA** checks across POUR:
    - **Contrast Engine**: Parse computed foreground/background RGB/RGBA colors (alpha-blended over parent background) for visible text nodes in Playwright; compute WCAG relative luminance ratio (`>= 4.5:1` AA normal, `>= 3.0:1` AA large `>= 18pt` or `14pt bold`, `>= 7.0:1` AAA normal).
    - **Alt-Text Taxonomy**: Separate `content_img` (requires meaningful `alt`), `control_img` (inside `<a>`/`<button>` requires accessible name -> AA failure if missing), `decorative_img` (`alt=""` or `role="presentation"`), and `tracking_pixel` (`<= 2x2px`, excluded from alt ratio).
    - **Heading & Landmark Audit**: Verify single `<h1>`, no skipped heading levels (`h1 -> h3`), presence of `<main>`, `<nav>`, `<header>`, `<footer>` landmarks.
    - **Keyboard & Focus Audit**: Detect `<div onclick>`/`<span onclick>` without `role`/`tabindex`/key handler, check `tabindex > 0` anti-pattern, skip-link check, `outline: none` without `:focus-visible` replacement.
    - **Touch Target Audit (WCAG 2.2 SC 2.5.8)**: Compute bounding boxes of interactive controls in mobile (`375x812`) & desktop (`1440x900`) viewports; flag targets `< 24x24 CSS px` (AA fail) and `< 44x44 CSS px` (advisory).
    - **Form & Language Audit**: Check `<html lang>` validity, label association for every non-hidden `<input>`/`<select>`/`<textarea>`, duplicate `id`s, `prefers-reduced-motion` support, and `meta[name="viewport"]` zoom locks.
- **FR-3.5 (`blog_studio`)**:
  - Deterministic `content_humanize`: strip zero-width/bidi/tag Unicode watermarks (preserving valid emoji ZWJ sequences) and perform conservative cliché mapping with full diff log.
  - E-E-A-T & Who/How/Why scorer + keyword cannibalization/cluster planner.

### FR-4: Google API Connectors (`google_connector`)
- **FR-4.1**: Fetch GSC `sites.list`, `searchanalytics.query` (dimensions: `query`, `page`, `device`, `country`, `date`; auto-paginate + separate dimensionless `totals` call), `urlInspection.index.inspect` (track 2,000/day quota), `sitemaps.list`.
- **FR-4.2**: Fetch GA4 `properties` list + `runReport` for Organic Search & `AI Assistants` channel metrics, landing page engagement, and daily time series.
- **FR-4.3**: Fetch PageSpeed Insights v5 (`PERFORMANCE`, `ACCESSIBILITY`, `SEO`, `BEST_PRACTICES`, `AGENTIC_BROWSING`) and CrUX 25-week history.
- **FR-4.4**: Cache Google API responses in DB with configurable TTL (default 6h for GSC/GA4, 24h for CrUX) and manual refresh button.

### FR-5: Drift Monitoring & Reporting
- **FR-5.1**: Capture baseline snapshots (`title`, `meta_description`, `canonical`, `robots`, `h1`, `h2`, `h3`, `schema_hash`, `html_hash`, `cwv`, `wcag_summary`, `status_code`).
- **FR-5.2**: Compare live page against baseline using deterministic severity rules (`CRITICAL`, `WARNING`, `INFO`) and store comparison diffs.
- **FR-5.3**: Export `audit-data.json` (validated by strict JSON schema + honesty gate), `FULL-AUDIT-REPORT.md`, `ACTION-PLAN.md`, Interactive HTML Workbench, A4 PDF, XLSX, and Fix Kit ZIP.

---

## 3. Non-Functional Requirements
- **NFR-1 Performance**:
  - Single-page quick audit (HTTP + SEO/AEO/GEO/HTML-WCAG) completes in `< 5s`.
  - Full Playwright-rendered single-page audit (including contrast + screenshots + accessibility tree) completes in `< 15s`.
  - API `p95` latency for dashboard/GSC/GA4 reads `< 250ms` (from cached snapshots).
- **NFR-2 Reliability & Resumability**:
  - Long-running crawls execute asynchronously with persistent job status (`queued`, `running`, `partial`, `completed`, `failed`, `blocked_by_waf`) and real-time progress polling/SSE.
- **NFR-3 Clean Code & Testing**:
  - Every module is pure-function-first where possible (parsers, scorers, validators decoupled from I/O).
  - Unit tests run offline with deterministic HTML/JSON fixtures (zero live network dependency in CI).
  - EchoSEO frontend itself achieves **>= 95 Lighthouse Accessibility** and **0 critical/serious `axe-core` violations**.
- **NFR-4 Portability**:
  - Runs seamlessly on macOS/Linux with SQLite locally, and supports PostgreSQL via `DATABASE_URL` env variable without schema rewrites.
