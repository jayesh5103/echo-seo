# 06 — Database Dictionary: EchoSEO

**Engine:** SQLite 3.51+ (WAL mode, dev/local) / PostgreSQL 16+ (production) via SQLAlchemy 2.0 ORM.
**ID Strategy:** UUID v4 stored as `CHAR(36)` in SQLite and native `UUID` in PostgreSQL.
**Timestamps:** UTC ISO-8601 (`DateTime(timezone=True)`).

---

## 1. `users`
Stores platform accounts for authentication and property ownership.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Unique user identifier |
| `email` | VARCHAR(255) | `UNIQUE, NOT NULL, INDEX` | Lowercased user login email |
| `full_name` | VARCHAR(120) | `NOT NULL` | Display name |
| `password_hash` | VARCHAR(255) | `NOT NULL` | Argon2id password hash |
| `role` | VARCHAR(20) | `NOT NULL, DEFAULT 'owner'` | `owner` \| `admin` \| `viewer` |
| `created_at` | TIMESTAMP | `NOT NULL` | Creation UTC timestamp |
| `updated_at` | TIMESTAMP | `NOT NULL` | Last update UTC timestamp |

---

## 2. `google_connections`
Encrypted credential vault for Google OAuth2 tokens, Service Accounts, and API keys.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Connection identifier |
| `user_id` | UUID | `FK -> users.id (CASCADE), NOT NULL, INDEX` | Owning user |
| `google_email` | VARCHAR(255) | `NULL` | Connected Google account or service account email |
| `auth_mode` | VARCHAR(30) | `NOT NULL` | `oauth2` \| `service_account` \| `api_key_only` |
| `encrypted_credentials` | TEXT | `NOT NULL` | AES-256-GCM encrypted JSON blob (`access_token`, `refresh_token`, `api_key`, etc.) |
| `scopes_granted` | JSON | `NOT NULL, DEFAULT '[]'` | List of granted Google OAuth scopes |
| `credential_tier` | INTEGER | `NOT NULL, DEFAULT 0` | `0`=API Key, `1`=+GSC, `2`=+GA4, `3`=+Ads |
| `status` | VARCHAR(20) | `NOT NULL, DEFAULT 'active'` | `active` \| `expired` \| `revoked` \| `error` |
| `created_at` | TIMESTAMP | `NOT NULL` | Created UTC timestamp |
| `updated_at` | TIMESTAMP | `NOT NULL` | Last refresh/update timestamp |

---

## 3. `properties`
Tracked websites, blogs, e-commerce stores, or local business domains.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Property identifier |
| `user_id` | UUID | `FK -> users.id (CASCADE), NOT NULL, INDEX` | Owning user |
| `google_connection_id` | UUID | `FK -> google_connections.id (SET NULL), NULL` | Linked Google credentials |
| `name` | VARCHAR(160) | `NOT NULL` | Human label (e.g., `My Tech Blog`) |
| `root_url` | VARCHAR(512) | `NOT NULL` | Canonical root URL (`https://example.com`) |
| `normalized_domain` | VARCHAR(255) | `NOT NULL, INDEX` | Hostname without scheme (`example.com`) |
| `asset_type` | VARCHAR(30) | `NOT NULL, DEFAULT 'website'` | `website` \| `blog` \| `ecommerce` \| `local` \| `agency` |
| `detected_industry` | VARCHAR(50) | `NULL` | Auto-detected classification from homepage signals |
| `gsc_property_uri` | VARCHAR(512) | `NULL` | Bound GSC property (`sc-domain:example.com` or URL prefix) |
| `ga4_property_id` | VARCHAR(64) | `NULL` | Bound GA4 property (`properties/123456789`) |
| `last_audited_at` | TIMESTAMP | `NULL` | Timestamp of most recent completed audit |
| `created_at` | TIMESTAMP | `NOT NULL` | Created UTC timestamp |

**Unique Constraint:** `(user_id, root_url)`

---

## 4. `audit_runs`
Represents a single execution of the EchoSEO 4-pillar audit pipeline.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Audit run identifier |
| `property_id` | UUID | `FK -> properties.id (CASCADE), NOT NULL, INDEX` | Audited property |
| `target_url` | VARCHAR(512) | `NOT NULL` | Starting URL (homepage or specific page/post) |
| `audit_scope` | VARCHAR(30) | `NOT NULL` | `full` \| `single_page` \| `blog_post` \| `wcag_only` |
| `status` | VARCHAR(30) | `NOT NULL, INDEX` | `queued` \| `running` \| `completed` \| `partial` \| `blocked_by_waf` \| `failed` |
| `progress_pct` | INTEGER | `NOT NULL, DEFAULT 0` | `0..100` live execution progress |
| `current_stage` | VARCHAR(80) | `NULL` | Current pipeline stage label for SSE UI |
| `health_score` | FLOAT | `NULL` | Weighted 0–100 overall score (`null` if blocked) |
| `seo_score` | FLOAT | `NULL` | 0–100 Classic SEO score |
| `aeo_score` | FLOAT | `NULL` | 0–100 Answer Engine Optimization score |
| `geo_score` | FLOAT | `NULL` | 0–100 Generative Engine & Agentic score |
| `wcag_score` | FLOAT | `NULL` | 0–100 WCAG 2.2 compliance score |
| `pages_crawled` | INTEGER | `NOT NULL, DEFAULT 0` | Total crawled URLs |
| `category_scores_json` | JSON | `NOT NULL, DEFAULT '{}'` | Per-category weights, raw scores, and unverified status |
| `audit_envelope_json` | JSON | `NOT NULL, DEFAULT '{}'` | Full validated `audit-data.json` deliverable envelope |
| `error_message` | TEXT | `NULL` | Safe error summary if failed or blocked |
| `started_at` | TIMESTAMP | `NULL` | Execution start UTC |
| `completed_at` | TIMESTAMP | `NULL` | Execution end UTC |
| `created_at` | TIMESTAMP | `NOT NULL` | Queued UTC |

---

## 5. `crawled_pages`
Per-URL parsed metadata, rendering diagnostics, and pillar metrics within an `audit_run`.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Page record identifier |
| `audit_run_id` | UUID | `FK -> audit_runs.id (CASCADE), NOT NULL, INDEX` | Parent audit run |
| `url` | VARCHAR(1024) | `NOT NULL` | Normalized page URL |
| `url_hash` | CHAR(16) | `NOT NULL, INDEX` | SHA-256 prefix of normalized URL |
| `status_code` | INTEGER | `NULL` | HTTP response status |
| `depth` | INTEGER | `NOT NULL, DEFAULT 0` | BFS click depth from `target_url` |
| `title` | VARCHAR(512) | `NULL` | `<title>` text |
| `meta_description` | TEXT | `NULL` | Meta description text |
| `canonical_url` | VARCHAR(1024) | `NULL` | Declared `<link rel="canonical">` |
| `h1_text` | VARCHAR(512) | `NULL` | Primary H1 text |
| `word_count` | INTEGER | `NOT NULL, DEFAULT 0` | Visible prose word count |
| `has_js_gap` | BOOLEAN | `NOT NULL, DEFAULT FALSE` | True if CSR/SSR mismatch detected |
| `seo_metrics_json` | JSON | `NOT NULL, DEFAULT '{}'` | Headers, TLS, hreflang, schema blocks, images, links |
| `aeo_metrics_json` | JSON | `NOT NULL, DEFAULT '{}'` | Question headings, 40–60w answer blocks, SXO page type |
| `geo_metrics_json` | JSON | `NOT NULL, DEFAULT '{}'` | Citability signals, AI crawler allowances, WebMCP |
| `wcag_metrics_json` | JSON | `NOT NULL, DEFAULT '{}'` | Contrast pairs, touch target counts, ARIA tree stats, alt taxonomy |
| `desktop_screenshot_path` | VARCHAR(512) | `NULL` | Relative path to `1440x900` ATF PNG |
| `mobile_screenshot_path` | VARCHAR(512) | `NULL` | Relative path to `375x812` ATF PNG |

---

## 6. `audit_findings`
Actionable issues and passed/info observations across all four pillars.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Finding identifier |
| `audit_run_id` | UUID | `FK -> audit_runs.id (CASCADE), NOT NULL, INDEX` | Parent audit run |
| `crawled_page_id` | UUID | `FK -> crawled_pages.id (CASCADE), NULL, INDEX` | Specific page (`NULL` = site-wide finding) |
| `pillar` | VARCHAR(10) | `NOT NULL, INDEX` | `SEO` \| `AEO` \| `GEO` \| `WCAG` |
| `category` | VARCHAR(64) | `NOT NULL` | e.g., `Crawlability`, `Contrast`, `Citability`, `Schema` |
| `rule_id` | VARCHAR(80) | `NOT NULL, INDEX` | Deterministic rule ID (e.g., `wcag-2.2-contrast-aa`) |
| `severity` | VARCHAR(16) | `NOT NULL, INDEX` | `Critical` \| `High` \| `Medium` \| `Low` \| `Info` |
| `wcag_level` | VARCHAR(8) | `NULL` | `A` \| `AA` \| `AAA` (only for `WCAG` pillar) |
| `title` | VARCHAR(255) | `NOT NULL` | Concise issue summary |
| `evidence` | TEXT | `NOT NULL` | Observed selectors, status codes, ratios, or counts |
| `recommendation` | TEXT | `NOT NULL` | Exact remediation steps |
| `effort` | VARCHAR(16) | `NOT NULL` | `Low` \| `Medium` \| `High` |
| `surface` | VARCHAR(32) | `NOT NULL` | `Codebase/CMS` \| `Hosting/DNS` \| `Off-Site` |
| `verify_check` | TEXT | `NOT NULL` | Falsifiable verification check |
| `is_resolved` | BOOLEAN | `NOT NULL, DEFAULT FALSE` | User-tracked resolution state |

---

## 7. `fix_kit_items`
Ready-to-paste deployable code/config snippets generated from verified audit data.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Fix item identifier |
| `audit_run_id` | UUID | `FK -> audit_runs.id (CASCADE), NOT NULL, INDEX` | Parent audit run |
| `filename` | VARCHAR(120) | `NOT NULL` | e.g., `01-organization-schema.jsonld`, `03-robots.txt` |
| `file_type` | VARCHAR(16) | `NOT NULL` | `jsonld` \| `txt` \| `csv` \| `md` \| `html` |
| `target_location` | VARCHAR(120) | `NOT NULL` | e.g., `Homepage <head>`, `/robots.txt` |
| `content` | TEXT | `NOT NULL` | Ready-to-paste payload |
| `ready_to_paste` | BOOLEAN | `NOT NULL, DEFAULT TRUE` | `false` if unconfirmed placeholders exist |
| `unconfirmed_facts_json` | JSON | `NOT NULL, DEFAULT '[]'` | List of `TO CONFIRM` items |

---

## 8. `drift_baselines` & `drift_comparisons`
Historical snapshots and diff records for regression monitoring.

### `drift_baselines`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Baseline ID |
| `property_id` | UUID | `FK -> properties.id (CASCADE), NOT NULL, INDEX` | Property |
| `url` | VARCHAR(1024) | `NOT NULL` | Normalized monitored URL |
| `url_hash` | CHAR(16) | `NOT NULL, INDEX` | SHA-256 prefix of normalized URL |
| `label` | VARCHAR(120) | `NULL` | Optional tag (e.g., `v2.1 Release`) |
| `status_code` | INTEGER | `NULL` | Captured HTTP status |
| `title` | VARCHAR(512) | `NULL` | Captured title |
| `meta_description` | TEXT | `NULL` | Captured meta description |
| `canonical_url` | VARCHAR(1024) | `NULL` | Captured canonical |
| `robots_directive` | VARCHAR(255) | `NULL` | Captured meta robots / X-Robots-Tag |
| `headings_json` | JSON | `NOT NULL, DEFAULT '{}'` | `h1`, `h2`, `h3` arrays |
| `schema_json` | JSON | `NOT NULL, DEFAULT '[]'` | Captured JSON-LD blocks |
| `cwv_json` | JSON | `NULL` | `{lcp, inp, cls}` snapshot |
| `wcag_summary_json` | JSON | `NULL` | `{aa_failures, contrast_failures, target_failures}` |
| `html_sha256` | CHAR(64) | `NOT NULL` | Content digest |
| `schema_sha256` | CHAR(64) | `NOT NULL` | Schema digest |
| `captured_at` | TIMESTAMP | `NOT NULL` | Snapshot UTC timestamp |

### `drift_comparisons`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Comparison ID |
| `baseline_id` | UUID | `FK -> drift_baselines.id (CASCADE), NOT NULL, INDEX` | Reference baseline |
| `url_hash` | CHAR(16) | `NOT NULL, INDEX` | URL hash |
| `critical_count` | INTEGER | `NOT NULL, DEFAULT 0` | Count of Critical regressions |
| `warning_count` | INTEGER | `NOT NULL, DEFAULT 0` | Count of Warnings |
| `info_count` | INTEGER | `NOT NULL, DEFAULT 0` | Count of Info diffs |
| `diff_results_json` | JSON | `NOT NULL` | Array of triggered rules with `old_value`, `new_value`, `severity` |
| `compared_at` | TIMESTAMP | `NOT NULL` | Comparison UTC timestamp |

---

## 9. `gsc_metrics_daily` & `ga4_metrics_daily`
Cached first-party Google Search Console and GA4 telemetry for fast correlation.

### `gsc_metrics_daily`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Row ID |
| `property_id` | UUID | `FK -> properties.id (CASCADE), NOT NULL, INDEX` | Property |
| `metric_date` | DATE | `NOT NULL, INDEX` | UTC/PT date from GSC |
| `page_url` | VARCHAR(1024) | `NOT NULL, DEFAULT ''` | Landing URL (`''` for aggregate) |
| `query_text` | VARCHAR(512) | `NOT NULL, DEFAULT ''` | Search query (`''` for aggregate) |
| `device` | VARCHAR(16) | `NOT NULL, DEFAULT 'ALL'` | `DESKTOP` \| `MOBILE` \| `TABLET` \| `ALL` |
| `country` | VARCHAR(8) | `NOT NULL, DEFAULT 'ALL'` | ISO country code or `ALL` |
| `clicks` | INTEGER | `NOT NULL, DEFAULT 0` | Clicks |
| `impressions` | INTEGER | `NOT NULL, DEFAULT 0` | Impressions |
| `ctr` | FLOAT | `NOT NULL, DEFAULT 0.0` | `0.0..1.0` |
| `position` | FLOAT | `NOT NULL, DEFAULT 0.0` | Average SERP position |
| `synced_at` | TIMESTAMP | `NOT NULL` | Sync UTC timestamp |

**Unique Index:** `(property_id, metric_date, page_url, query_text, device, country)`

### `ga4_metrics_daily`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Row ID |
| `property_id` | UUID | `FK -> properties.id (CASCADE), NOT NULL, INDEX` | Property |
| `metric_date` | DATE | `NOT NULL, INDEX` | Date from GA4 |
| `landing_page` | VARCHAR(1024) | `NOT NULL, DEFAULT ''` | Landing page path |
| `channel_group` | VARCHAR(64) | `NOT NULL` | e.g., `Organic Search`, `AI Assistants`, `Direct` |
| `source_medium` | VARCHAR(128) | `NOT NULL, DEFAULT ''` | e.g., `chatgpt.com / ai-assistant` |
| `sessions` | INTEGER | `NOT NULL, DEFAULT 0` | Sessions |
| `users` | INTEGER | `NOT NULL, DEFAULT 0` | Active users |
| `engagement_rate` | FLOAT | `NOT NULL, DEFAULT 0.0` | `0.0..1.0` |
| `bounce_rate` | FLOAT | `NOT NULL, DEFAULT 0.0` | `0.0..1.0` |
| `conversions` | INTEGER | `NOT NULL, DEFAULT 0` | Key events / conversions |
| `synced_at` | TIMESTAMP | `NOT NULL` | Sync UTC timestamp |

**Unique Index:** `(property_id, metric_date, landing_page, channel_group, source_medium)`

---

## 10. `content_clusters` & `content_drafts`
Blog & content intelligence workspace tables.

### `content_clusters`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Cluster ID |
| `property_id` | UUID | `FK -> properties.id (CASCADE), NOT NULL, INDEX` | Property |
| `seed_keyword` | VARCHAR(255) | `NOT NULL` | Seed topic |
| `pillar_title` | VARCHAR(255) | `NOT NULL` | Proposed pillar page title |
| `cluster_map_json` | JSON | `NOT NULL` | Hub-and-spoke graph, intents, internal link matrix |
| `created_at` | TIMESTAMP | `NOT NULL` | Created UTC |

### `content_drafts`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | `PK, NOT NULL` | Draft ID |
| `property_id` | UUID | `FK -> properties.id (CASCADE), NOT NULL, INDEX` | Property |
| `cluster_id` | UUID | `FK -> content_clusters.id (SET NULL), NULL` | Optional parent cluster |
| `title` | VARCHAR(255) | `NOT NULL` | Article/page title |
| `target_keyword` | VARCHAR(255) | `NULL` | Primary keyword |
| `target_url` | VARCHAR(1024) | `NULL` | Planned or live URL |
| `markdown_body` | TEXT | `NOT NULL` | Draft Markdown content |
| `eeat_score` | FLOAT | `NULL` | Who/How/Why E-E-A-T score |
| `aeo_readiness_score` | FLOAT | `NULL` | Direct answer + question structure score |
| `pre_publish_checks_json` | JSON | `NOT NULL, DEFAULT '{}'` | Checklist & humanizer diff summary |
| `status` | VARCHAR(24) | `NOT NULL, DEFAULT 'draft'` | `draft` \| `ready` \| `published` |
| `updated_at` | TIMESTAMP | `NOT NULL` | Updated UTC |
