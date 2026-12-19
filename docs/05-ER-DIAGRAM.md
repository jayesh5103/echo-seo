# 05 — Entity-Relationship Diagram (Chen / Chain Notation & Crow's Foot)

This document presents the **EchoSEO** data model using:
1. **Chen (Chain) Notation ER Diagram** — Standard Peter Chen ER symbols:
   - `[ENTITY]` = Strong Entity (Rectangle)
   - `[[WEAK ENTITY]]` = Weak Entity (Double Rectangle)
   - `{RELATIONSHIP}` = Relationship (Diamond) with `1` / `N` / `M` cardinalities
   - `([pk_attr])` = Primary Key (underlined) & Attributes (Ovals)
2. **Crow's Foot Mermaid `erDiagram`** — Complete attribute & foreign-key view for SQL implementation.

---

## 1. Chen (Chain) Notation ER Diagram

```mermaid
flowchart LR
    %% Styling for Chen Notation
    classDef entity fill:#1D1827,stroke:#C88BFF,stroke-width:2px,color:#FFFFFF,rx:0,ry:0
    classDef weak fill:#1D1827,stroke:#C6F3B7,stroke-width:3px,color:#FFFFFF
    classDef rel fill:#251E33,stroke:#FFD269,stroke-width:2px,color:#FFD269
    classDef pk fill:#131018,stroke:#C88BFF,stroke-width:1.5px,color:#C88BFF
    classDef attr fill:#131018,stroke:#6F687D,stroke-width:1px,color:#B0ABB8

    %% Entities
    USER["USER"]:::entity
    GCONN["GOOGLE_CONNECTION"]:::entity
    PROP["PROPERTY"]:::entity
    AUDIT["AUDIT_RUN"]:::entity
    PAGE["CRAWLED_PAGE"]:::weak
    FIND["AUDIT_FINDING"]:::weak
    FIX["FIX_KIT_ITEM"]:::weak
    DRIFT_B["DRIFT_BASELINE"]:::entity
    DRIFT_C["DRIFT_COMPARISON"]:::weak
    GSC_M["GSC_METRIC_DAILY"]:::weak
    GA4_M["GA4_METRIC_DAILY"]:::weak
    BLOG_C["CONTENT_CLUSTER"]:::entity
    BLOG_D["CONTENT_DRAFT"]:::entity

    %% Relationships (Diamonds)
    R_USER_GCONN{"authorizes"}:::rel
    R_USER_PROP{"owns"}:::rel
    R_GCONN_PROP{"syncs_with"}:::rel
    R_PROP_AUDIT{"undergoes"}:::rel
    R_AUDIT_PAGE{"crawls"}:::rel
    R_AUDIT_FIND{"produces"}:::rel
    R_PAGE_FIND{"exhibits"}:::rel
    R_AUDIT_FIX{"generates"}:::rel
    R_PROP_DRIFT{"tracks"}:::rel
    R_DRIFT_COMP{"compares_to"}:::rel
    R_PROP_GSC{"records_gsc"}:::rel
    R_PROP_GA4{"records_ga4"}:::rel
    R_PROP_CLUST{"organizes"}:::rel
    R_CLUST_DRAFT{"contains"}:::rel

    %% Cardinality Connections
    USER ---|"1"| R_USER_GCONN ---|"N"| GCONN
    USER ---|"1"| R_USER_PROP ---|"N"| PROP
    GCONN ---|"0..1"| R_GCONN_PROP ---|"N"| PROP

    PROP ---|"1"| R_PROP_AUDIT ---|"N"| AUDIT
    AUDIT ---|"1"| R_AUDIT_PAGE ---|"N"| PAGE
    AUDIT ---|"1"| R_AUDIT_FIND ---|"N"| FIND
    PAGE ---|"0..1"| R_PAGE_FIND ---|"N"| FIND
    AUDIT ---|"1"| R_AUDIT_FIX ---|"N"| FIX

    PROP ---|"1"| R_PROP_DRIFT ---|"N"| DRIFT_B
    DRIFT_B ---|"1"| R_DRIFT_COMP ---|"N"| DRIFT_C

    PROP ---|"1"| R_PROP_GSC ---|"N"| GSC_M
    PROP ---|"1"| R_PROP_GA4 ---|"N"| GA4_M

    PROP ---|"1"| R_PROP_CLUST ---|"N"| BLOG_C
    BLOG_C ---|"0..1"| R_CLUST_DRAFT ---|"N"| BLOG_D

    %% Key Attributes (Chen Ovals)
    A_USER_PK(["<u>user_id</u>"]):::pk --- USER
    A_USER_EM(["email"]):::attr --- USER
    A_PROP_PK(["<u>property_id</u>"]):::pk --- PROP
    A_PROP_URL(["root_url"]):::attr --- PROP
    A_PROP_TYPE(["asset_type"]):::attr --- PROP
    A_AUD_PK(["<u>audit_id</u>"]):::pk --- AUDIT
    A_AUD_SC(["health_score"]):::attr --- AUDIT
    A_PAGE_PK(["<u>page_id</u>"]):::pk --- PAGE
    A_FIND_PK(["<u>finding_id</u>"]):::pk --- FIND
    A_FIND_PIL(["pillar"]):::attr --- FIND
    A_FIND_SEV(["severity"]):::attr --- FIND
```

### ASCII Chen Reference Summary (For Plain-Text Terminals & Universal Readers)

```text
  (user_id)                    (property_id)  (root_url)         (audit_id)  (health_score)
      │                              │           │                   │            │
  ┌───┴────┐    1    ┌──────┐   N ┌──┴───────────┴─┐   1   ┌─────────┴──┐   N  ┌──┴────────┐
  │  USER  ├─────────┤ owns ├─────┤    PROPERTY    ├───────┤ undergoes  ├──────┤ AUDIT_RUN │
  └────────┘         └──────┘     └─┬───┬────┬───┬─┘       └────────────┘      └─┬───┬───┬─┘
      │1                            │1  │1   │1  │1                              │1  │1  │1
      │                             │   │    │   │                               │   │   │
  ┌───┴────────┐                    │   │    │   └───(N) GOOGLE_CONNECTION       │   │   └───(N) [[FIX_KIT_ITEM]]
  │ authorizes │                    │   │    │           (oauth_vault)           │   │
  └─────┬──────┘                    │   │    │                                   │   └───────(N) [[AUDIT_FINDING]]
        │N                          │   │    └───(N) [[GSC_METRIC_DAILY]]        │              (SEO|AEO|GEO|WCAG)
  ┌─────┴─────────────┐             │   │                                        │
  │ GOOGLE_CONNECTION │             │   └────────(N) [[GA4_METRIC_DAILY]]        └───────────(N) [[CRAWLED_PAGE]]
  └───────────────────┘             │                                                           (page_id, js_gap)
                                    ├────────────(N) DRIFT_BASELINE ──1──<compares_to>──N── [[DRIFT_COMPARISON]]
                                    │
                                    └────────────(N) CONTENT_CLUSTER ──0..1──<contains>──N── CONTENT_DRAFT
```

---

## 2. Detailed Crow's Foot ER Diagram (Schema View)

```mermaid
erDiagram
    USERS ||--o{ GOOGLE_CONNECTIONS : authorizes
    USERS ||--o{ PROPERTIES : owns
    GOOGLE_CONNECTIONS ||--o{ PROPERTIES : "provides telemetry for"

    PROPERTIES ||--o{ AUDIT_RUNS : undergoes
    PROPERTIES ||--o{ DRIFT_BASELINES : tracks
    PROPERTIES ||--o{ GSC_METRICS_DAILY : records
    PROPERTIES ||--o{ GA4_METRICS_DAILY : records
    PROPERTIES ||--o{ CONTENT_CLUSTERS : organizes
    PROPERTIES ||--o{ CONTENT_DRAFTS : hosts

    AUDIT_RUNS ||--o{ CRAWLED_PAGES : crawls
    AUDIT_RUNS ||--o{ AUDIT_FINDINGS : produces
    AUDIT_RUNS ||--o{ FIX_KIT_ITEMS : generates
    CRAWLED_PAGES ||--o{ AUDIT_FINDINGS : "scoped to"

    DRIFT_BASELINES ||--o{ DRIFT_COMPARISONS : "compared against"
    CONTENT_CLUSTERS ||--o{ CONTENT_DRAFTS : groups

    USERS {
        uuid id PK
        string email UK
        string full_name
        string password_hash
        string role
        datetime created_at
    }

    GOOGLE_CONNECTIONS {
        uuid id PK
        uuid user_id FK
        string google_email
        string auth_mode "oauth2 | service_account"
        text encrypted_credentials
        json scopes_granted
        integer credential_tier "0..3"
        string status "active | expired | revoked"
        datetime updated_at
    }

    PROPERTIES {
        uuid id PK
        uuid user_id FK
        uuid google_connection_id FK "nullable"
        string name
        string root_url
        string normalized_domain
        string asset_type "website | blog | ecommerce | local | agency"
        string detected_industry
        string gsc_property_uri "nullable"
        string ga4_property_id "nullable"
        datetime last_audited_at
        datetime created_at
    }

    AUDIT_RUNS {
        uuid id PK
        uuid property_id FK
        string audit_scope "full | single_page | blog_post | wcag_only"
        string status "queued | running | completed | partial | blocked_by_waf | failed"
        float health_score "nullable"
        float seo_score "nullable"
        float aeo_score "nullable"
        float geo_score "nullable"
        float wcag_score "nullable"
        integer pages_crawled
        json category_scores_json
        json audit_envelope_json
        text error_message "nullable"
        datetime started_at
        datetime completed_at
    }

    CRAWLED_PAGES {
        uuid id PK
        uuid audit_run_id FK
        string url
        string url_hash
        integer status_code
        integer depth
        string title
        string meta_description
        string canonical_url
        string h1_text
        integer word_count
        boolean has_js_gap
        json seo_metrics_json
        json aeo_metrics_json
        json geo_metrics_json
        json wcag_metrics_json
        string desktop_screenshot_path "nullable"
        string mobile_screenshot_path "nullable"
    }

    AUDIT_FINDINGS {
        uuid id PK
        uuid audit_run_id FK
        uuid crawled_page_id FK "nullable (site-wide if null)"
        string pillar "SEO | AEO | GEO | WCAG"
        string category
        string rule_id
        string severity "Critical | High | Medium | Low | Info"
        string wcag_level "A | AA | AAA | null"
        string title
        text evidence
        text recommendation
        string effort "Low | Medium | High"
        string surface "Codebase/CMS | Hosting/DNS | Off-Site"
        string verify_check
        boolean is_resolved
    }

    FIX_KIT_ITEMS {
        uuid id PK
        uuid audit_run_id FK
        string filename
        string file_type "jsonld | txt | csv | md | html"
        string target_location
        text content
        boolean ready_to_paste
        json unconfirmed_facts_json
    }

    DRIFT_BASELINES {
        uuid id PK
        uuid property_id FK
        string url
        string url_hash
        string label
        integer status_code
        string title
        text meta_description
        string canonical_url
        string robots_directive
        json headings_json
        json schema_json
        json cwv_json
        json wcag_summary_json
        string html_sha256
        string schema_sha256
        datetime captured_at
    }

    DRIFT_COMPARISONS {
        uuid id PK
        uuid baseline_id FK
        string url_hash
        integer critical_count
        integer warning_count
        integer info_count
        json diff_results_json
        datetime compared_at
    }

    GSC_METRICS_DAILY {
        uuid id PK
        uuid property_id FK
        date metric_date
        string page_url
        string query_text
        string device "DESKTOP | MOBILE | TABLET | ALL"
        string country
        integer clicks
        integer impressions
        float ctr
        float position
        datetime synced_at
    }

    GA4_METRICS_DAILY {
        uuid id PK
        uuid property_id FK
        date metric_date
        string landing_page
        string channel_group "Organic Search | AI Assistants | Direct | Referral"
        string source_medium
        integer sessions
        integer users
        float engagement_rate
        float bounce_rate
        integer conversions
        datetime synced_at
    }

    CONTENT_CLUSTERS {
        uuid id PK
        uuid property_id FK
        string seed_keyword
        string pillar_title
        json cluster_map_json
        datetime created_at
    }

    CONTENT_DRAFTS {
        uuid id PK
        uuid property_id FK
        uuid cluster_id FK "nullable"
        string title
        string target_keyword
        string target_url
        text markdown_body
        float eeat_score "nullable"
        float aeo_readiness_score "nullable"
        json pre_publish_checks_json
        string status "draft | ready | published"
        datetime updated_at
    }
```
