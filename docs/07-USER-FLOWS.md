# 07 — User Flows & Application Flow (`APP_FLOW.md`)

This document maps every screen, route, primary action, and user journey in **EchoSEO**, honoring the Jobs/Ive rule: **one primary CTA per screen, calm navigation, and zero dead ends**.

---

## 1. Route & Screen Inventory

| Route | Screen Name | Primary CTA | Purpose |
|---|---|---|---|
| `/` | Landing & Hero Entry | `Launch Audit` (or `Open Workspace`) | Poe/Echo dark-glass hero, instant URL quick-check or sign-in |
| `/auth/login` | Sign In / Register | `Continue` | Local auth + onboarding entry |
| `/workspace` | Command Center | `Run New Audit` | Property overview: Health Score, 4 Pillar cards (SEO/AEO/GEO/WCAG), GSC+GA4 pulse |
| `/properties/new` | Add Property & Connect Google | `Save & Run First Audit` | Add Website/Blog/Store URL + optional OAuth2 GSC/GA4 binding |
| `/audits/[id]` | Unified Audit Explorer | `Open Fix Kit` | Executive verdict, 4-pillar tabs, severity filterable findings, page breakdown |
| `/audits/[id]/pages/[pageId]` | Single-Page Deep Dive | `Copy Page Fixes` | Raw vs Rendered DOM `js_gap`, screenshots, WCAG contrast/target overlay, Schema |
| `/telemetry` | GSC & GA4 Hub | `Sync Google Data` | Search Analytics, Quick-Win queries (pos 4–10), URL Inspection, GA4 Organic + AI Assistants |
| `/blog` | Blog & Content Studio | `Audit Draft` | Keyword clusters, content briefs, E-E-A-T + AEO scorer, Watermark/AI-Phrase Humanizer |
| `/drift` | Drift & Regression Monitor | `Compare Live Now` | Baselines timeline, 17-rule diffs, Critical regression alerts |
| `/settings/integrations` | Google & API Vault | `Connect Google (OAuth2)` | Manage OAuth2, Service Account JSON, PSI API key, Credential Tier status |

---

## 2. Core User Flows

### Flow A: First-Time Onboarding -> Add Website/Blog -> First 4-Pillar Audit
```mermaid
flowchart TD
    A["1. Landing Hero (/)"] -->|"Click 'Start Free Audit' or Enter URL"| B{"Authenticated?"}
    B -->|"No"| C["Sign In / Create Local Account (/auth/login)"]
    C --> D["2. Add Property (/properties/new)"]
    B -->|"Yes"| D
    D -->|"Enter URL + Select Asset Type (Website / Blog / Store)"| E["Optional: Connect Google (GSC + GA4)"]
    E -->|"Save & Run First Audit"| F["3. Live Audit Stream (/audits/[id])"]
    F -->|"SSE Stages: Preflight -> Crawl -> SEO/AEO/GEO/WCAG -> Fix Kit"| G["4. Executive Audit Report"]
    G -->|"Inspect Pillar Tab (SEO / AEO / GEO / WCAG)"| H["Drill into Findings + Verify Checks"]
    G -->|"Click 'Open Fix Kit'"| I["Copy JSON-LD / robots.txt / WCAG Patches or Export PDF/HTML/XLSX"]
```

### Flow B: Connecting Google Search Console (GSC) & Google Analytics 4 (GA4)
```mermaid
flowchart LR
    U["User on /settings/integrations or /telemetry"] -->|"Click 'Connect Google Account'"| O["Backend generates PKCE + State CSRF -> Google OAuth2 Consent"]
    O -->|"User grants webmasters.readonly + analytics.readonly"| CB["GET /api/v1/google/oauth/callback"]
    CB -->|"Verify State + Exchange Code -> AES-256-GCM Encrypt Tokens"| PROP["Fetch GSC Sites & GA4 Properties"]
    PROP -->|"User maps Property -> GSC URI + GA4 ID"| SYNC["Initial 28-Day Sync (GSC + GA4 + PSI/CrUX)"]
    SYNC -->|"Done"| DASH["Telemetry Hub: Quick Wins + AI Assistants Channel + Audit Score Correlation"]
```

**Edge & Error Paths:**
- If user denies consent -> Return calmly to `/settings/integrations` with `"Google connection cancelled. Audits still run in full crawl mode without GSC/GA4."`
- If token expires -> Auto-refresh using encrypted `refresh_token`; if revoked (`invalid_grant`), set connection status `revoked` and show inline `"Reconnect Google"` pill.

### Flow C: Blog Post Optimization & Pre-Publish Gate
```mermaid
flowchart TD
    S["Blogger opens /blog"] -->|"Option 1: Topic Discovery"| CL["Generate Keyword Cluster & Brief from Site + GSC"]
    S -->|"Option 2: Optimize Existing/New Draft"| ED["Paste Markdown/HTML or Select Blog URL"]
    ED -->|"Click 'Analyze Draft'"| SC["Run E-E-A-T (Who/How/Why) + AEO Direct-Answer + Readability"]
    SC -->|"Click 'Clean Watermarks & AI Phrasing'"| HM["Deterministic Humanizer Diff (Zero-Width Strip + Cliché Swaps)"]
    HM -->|"Click 'Run Pre-Publish Gate'"| PG{"All Gates Pass?\n(Title, Meta, H1, Schema, Alt, WCAG)"}
    PG -->|"Gaps Found"| FIX["Inline Fix Suggestions + Copyable BlogPosting JSON-LD"]
    PG -->|"Pass"| PUB["Mark 'Ready to Publish' + Export Markdown/HTML"]
```

### Flow D: Drift Baseline & Deployment Regression Check
```mermaid
flowchart LR
    B["Capture Baseline Snapshot (/drift)"] -->|"Deploy site/blog changes"| C["Click 'Compare Live Now'"]
    C -->|"Run 17 Diff Rules (Title, Meta, Canonical, Noindex, Schema, CWV, WCAG)"| R{"Regressions Found?"}
    R -->|"Critical (e.g., accidental noindex or contrast drop)"| AL["Red Critical Diff Card + Rollback/Fix Guidance"]
    R -->|"None / Info only"| OK["Mint 'No SEO/WCAG Regressions' Badge"]
```

---

## 3. Global UI State Rules (Every Screen)
1. **Empty State**: Never render `"No data"` or a blank table. Explain *why* it's empty (e.g., `"Connect Google Search Console to see live clicks and position 4–10 quick wins"`) with **one** clear CTA button.
2. **Loading State**: Layout-matched glass skeleton placeholders (never full-screen blocking spinners except initial auth check).
3. **Error State**: Calm, human-readable message with a recovery action (`Retry`, `Check URL`, `Reconnect Google`)—never raw Python tracebacks.
4. **Honest Metrics**: Unmeasured values render as `—` with subtle muted tooltip explaining which integration measures them.
