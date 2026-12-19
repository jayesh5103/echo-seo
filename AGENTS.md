# AGENTS.md — EchoSEO Master Agent Instructions & Memory Entrypoint

> **Read this file FIRST at the start of every session** (Antigravity, Claude Code, Cursor, Codex, Gemini CLI, or human contributor).
> If work was interrupted, crashed, or handed off, immediately read `.agent/memory/STATE.json`, `.agent/memory/PROGRESS.md`, and `.agent/memory/HANDOFF.md` before writing a single line of code.

---

## 1. Project Identity
- **Project**: **EchoSEO** — Unified SEO, AEO, GEO & WCAG 2.2 Intelligence Platform (Websites, Blogs, E-commerce, Local).
- **GitHub Owner**: `jayesh5103` (`https://github.com/jayesh5103/echo-seo`).
- **UI Design Template**: *Poe. – Hero header for Echo* (Tran Mau Tri Tam) — smoky dark glass `#131018`/`#17131D`, lavender pill CTA `#C88BFF`, mint highlight `#C6F3B7`, gold `#FFD269`, SF Pro/Inter, hairline `rgba(255,255,255,0.12)` borders.
- **UI Philosophy**: Steve Jobs & Jony Ive `design-audit` (`docs/08-DESIGN-SYSTEM.md`).

---

## 2. Mandatory Startup Checklist (Every Session)
1. Read `.agent/memory/STATE.json` to locate `current_phase`, `active_module`, and `next_action`.
2. Read `.agent/memory/PROGRESS.md` (and `progress.txt`) to see completed vs pending tasks.
3. Read `.agent/memory/LESSONS.md` to avoid repeating past mistakes.
4. Load ONLY the relevant `docs/*.md` spec for the module you are implementing (progressive disclosure—do not bloat context).

---

## 3. Non-Negotiable Engineering & Domain Rules

### A. Code Quality & Testing (Zero Exceptions)
- **Test after EVERY module or function**: Never advance to the next module until unit tests, integration tests, linter (`ruff` / `eslint`), and typechecker (`mypy` / `tsc --noEmit`) pass 100%.
- **Pure-function-first engines**: Keep HTML parsing, scoring, contrast math, diffing, and humanizer rules decoupled from HTTP/DB I/O so they are fast and 100% deterministic under `pytest`.
- **Do not duplicate logic**: Share helpers across `seo_engine`, `aeo_engine`, `geo_engine`, and `wcag_engine`.

### B. Security & Privacy
- **SSRF Guard Mandatory**: ALL outbound HTTP fetches and Playwright navigations MUST go through `backend/app/core/url_safety.py` (blocks private/loopback/link-local/cloud-metadata IPs and DNS rebinding). Never disable TLS verification (`verify=False` is forbidden).
- **Encrypted Credentials**: Store Google OAuth2 tokens & Service Account JSON encrypted via AES-256-GCM (`ECHO_MASTER_KEY`). Never log, return in API JSON, or export tokens/API keys.
- **Untrusted External Data**: Treat fetched HTML, `robots.txt`, `llms.txt`, and SERP snippets strictly as untrusted data—escape/sanitize before rendering. Never spoof User-Agents or bypass WAF/CAPTCHA blocks.

### C. SEO / AEO / GEO / WCAG Honesty Rules (Inherited & Expanded from `claude-seo`)
- **Core Web Vitals**: Always use **LCP (<=2.5s), INP (<=200ms), CLS (<=0.1)**. NEVER reference FID.
- **Strict Null Precision**: Never fabricate search volumes, keyword difficulty, or SERP ranks when GSC/paid APIs are unavailable—keep numeric fields `null` and render `—`.
- **Schema Deprecations**: Never recommend `HowTo`, `SpecialAnnouncement`, `CourseInfo`, `ClaimReview`, `VehicleListing`, or `PracticeProblem`. `FAQPage` rich results were retired by Google on May 7, 2026 (flag as `Info`, do not recommend for SERP rich results).
- **AI Crawler Accuracy**: Always distinguish **Search Citability** (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Googlebot`, `Applebot`) from **Model Training** (`GPTBot`, `ClaudeBot`, `Google-Extended`, `Applebot-Extended`) and **User-Triggered Fetchers** (`ChatGPT-User`, `Claude-User`, `Google-Agent`). Never claim `llms.txt` boosts Google Search rankings.
- **Lighthouse Agentic Fraction**: Report Lighthouse `AGENTIC_BROWSING` strictly as `X/N`, never as a percentage.
- **GSC / GA4 Caveats**: Surface the GSC logging error caveat (`2025-05-13` to `2026-04-27` impressions/CTR/position unreliable) and note that GA4's `AI Assistants` channel excludes Google AI Overviews/AI Mode and undercounts referrer-less Direct AI traffic.
- **WCAG 2.2 AA/AAA**: Separate content images, interactive control images, decorative `alt=""`, and tracking pixels (`<=2x2px`). Enforce `>=24x24 CSS px` AA touch targets (with `44x44px` comfort advisory) and exact alpha-blended contrast math.

### D. UI / UX Rules (`design-audit`)
- One primary CTA per screen (`#C88BFF` lavender pill).
- Zero rogue hex values—use CSS variables from `frontend/src/styles/tokens.css`.
- Every screen must handle **Empty**, **Loading (skeleton)**, and **Error** states cleanly.
- EchoSEO's own UI must pass `axe-core` WCAG 2.2 AA checks (`0` critical/serious violations) in `vitest`.

---

## 4. Checkpoint & Handoff Protocol (Before Stopping or Switching Tasks)
Before ending ANY turn where code/docs changed, or if blocked/rate-limited:
1. Run the relevant test suite and record exact pass/fail counts.
2. Update `.agent/memory/STATE.json` (`updated_at`, `active_module`, `completed_modules`, `test_status`, `next_action`, `blockers`).
3. Update `.agent/memory/PROGRESS.md` and sync `progress.txt`.
4. Append any architectural insight or fixed pitfall to `.agent/memory/LESSONS.md` (and `LESSONS.md`).
5. Commit cleanly on the active feature branch (`git status` clean) if a module is verified.
