export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export function formatScore(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  return Math.round(value).toString();
}

export function formatMetric(
  value: number | null | undefined,
  suffix = ""
): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  return `${value.toLocaleString()}${suffix}`;
}

export function getStoredToken(): string | null {
  if (
    typeof window === "undefined" ||
    typeof window.localStorage?.getItem !== "function"
  ) {
    return null;
  }
  return window.localStorage.getItem("echo_access_token");
}

export function setStoredToken(token: string | null): void {
  if (
    typeof window === "undefined" ||
    typeof window.localStorage?.setItem !== "function"
  ) {
    return;
  }
  if (token) {
    window.localStorage.setItem("echo_access_token", token);
  } else {
    window.localStorage.removeItem("echo_access_token");
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = (await res.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // keep status message
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export interface UserDto {
  id: string;
  email: string;
  full_name: string;
  role: string;
}

export interface PropertyDto {
  id: string;
  name: string;
  root_url: string;
  normalized_domain: string;
  asset_type: string;
  gsc_property_uri: string | null;
  ga4_property_id: string | null;
  last_audited_at: string | null;
  created_at: string;
}

export interface AuditRunDto {
  id: string;
  property_id: string;
  target_url: string;
  audit_scope: string;
  status: string;
  progress_pct: number;
  current_stage: string | null;
  health_score: number | null;
  seo_score: number | null;
  aeo_score: number | null;
  geo_score: number | null;
  wcag_score: number | null;
  pages_crawled: number;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
  category_scores_json?: Record<string, unknown>;
  audit_envelope_json?: Record<string, unknown>;
}

export interface AuditFindingDto {
  id: string;
  audit_run_id: string;
  crawled_page_id: string | null;
  pillar: "SEO" | "AEO" | "GEO" | "WCAG";
  category: string;
  rule_id: string;
  severity: "Critical" | "High" | "Medium" | "Low" | "Info";
  wcag_level: "A" | "AA" | "AAA" | null;
  title: string;
  evidence: string;
  recommendation: string;
  effort: string;
  surface: string;
  verify_check: string;
  is_resolved: boolean;
}

export interface FixKitItemDto {
  id: string;
  filename: string;
  file_type: string;
  target_location: string;
  content: string;
  ready_to_paste: boolean;
  unconfirmed_facts_json: string[];
}

export interface GoogleConnectionDto {
  id: string;
  google_email: string | null;
  auth_mode: string;
  scopes_granted: string[];
  credential_tier: number;
  status: string;
}

export interface DriftBaselineDto {
  id: string;
  property_id: string;
  url: string;
  label: string | null;
  status_code: number | null;
  title: string | null;
  canonical_url: string | null;
  captured_at: string;
}

export interface DriftComparisonDto {
  id: string;
  baseline_id: string;
  critical_count: number;
  warning_count: number;
  info_count: number;
  diff_results_json: Array<{
    rule_id: string;
    severity: string;
    field: string;
    title: string;
    old_value: unknown;
    new_value: unknown;
    remediation: string;
  }>;
  compared_at: string;
}

export interface DashboardSummaryDto {
  properties: PropertySummaryDto[];
  overall_health: number | null;
  total_issues: number;
  severity_counts: {
    critical: number;
    high: number;
    medium: number;
    low: number;
    info: number;
  };
  pillar_counts: {
    seo: number;
    aeo: number;
    geo: number;
    wcag: number;
  };
  quick_wins: PlainEnglishFindingDto[];
  trend: Array<{ date: string; score: number }>;
  category_scores: {
    seo: number | null;
    aeo: number | null;
    geo: number | null;
    wcag: number | null;
  };
  generated_at: string;
}

export interface PropertySummaryDto {
  id: string;
  name: string;
  root_url: string;
  asset_type: string;
  latest_health_score: number | null;
  latest_seo_score: number | null;
  latest_aeo_score: number | null;
  latest_geo_score: number | null;
  latest_wcag_score: number | null;
  latest_status: string | null;
  pages_crawled: number;
  last_audited_at: string | null;
  target_url: string | null;
}

export interface PlainEnglishFindingDto {
  id: string;
  audit_run_id: string;
  crawled_page_id: string | null;
  pillar: "SEO" | "AEO" | "GEO" | "WCAG";
  category: string;
  rule_id: string;
  severity: "Critical" | "High" | "Medium" | "Low" | "Info";
  wcag_level: "A" | "AA" | "AAA" | null;
  title: string;
  evidence: string;
  recommendation: string;
  effort: string;
  surface: string;
  verify_check: string;
  is_resolved: boolean;
  plain_english: {
    title: string;
    what_it_means: string;
    why_it_matters: string;
    how_to_fix: string;
    business_impact: string;
    fix_effort: string;
    estimated_traffic_impact: string;
  };
}

export interface ExecutiveEnvelopeDto {
  audit_id: string;
  target_url: string;
  status: string;
  scores: {
    health: number | null;
    seo: number | null;
    aeo: number | null;
    geo: number | null;
    wcag: number | null;
  };
  pages_crawled: number;
  created_at: string | null;
  completed_at: string | null;
  findings: PlainEnglishFindingDto[];
  top_priorities: PlainEnglishFindingDto[];
  impact_summary: string;
  total_findings: number;
  resolved_count: number;
  property_name: string;
}

export interface CompetitorDto {
  id: string;
  user_id: string;
  name: string;
  domain: string;
  created_at: string;
  latest_snapshot: {
    id: string;
    seo_score: number | null;
    wcag_score: number | null;
    geo_score: number | null;
    title: string | null;
    h1: string | null;
    word_count: number;
    has_schema: boolean;
    captured_at: string;
  } | null;
}

export interface CompetitorSnapshotDto {
  id: string;
  competitor_id: string;
  seo_score: number | null;
  wcag_score: number | null;
  geo_score: number | null;
  title: string | null;
  h1: string | null;
  word_count: number;
  has_schema: boolean;
  captured_at: string;
}

export interface CompetitorKeywordGapDto {
  id: string;
  competitor_id: string;
  keyword: string;
  competitor_position: number | null;
  our_position: number | null;
  status: string;
}

export interface CreateCompetitorRequest {
  name: string;
  domain: string;
}

export interface AddKeywordGapRequest {
  keyword: string;
  competitor_position?: number | null;
  our_position?: number | null;
  status?: string;
}

export interface ContentGapDto {
  id: string;
  user_id: string;
  competitor_id: string | null;
  competitor_name: string | null;
  keyword: string;
  competitor_position: number | null;
  our_position: number | null;
  search_volume: number | null;
  keyword_difficulty: number | null;
  status: string;
  content_draft_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface CreateContentGapRequest {
  keyword: string;
  competitor_id?: string | null;
  competitor_position?: number | null;
  our_position?: number | null;
  search_volume?: number | null;
  keyword_difficulty?: number | null;
  status?: string;
}

export interface UpdateContentGapRequest {
  competitor_position?: number | null;
  our_position?: number | null;
  search_volume?: number | null;
  keyword_difficulty?: number | null;
  status?: string;
}

export interface GenerateBriefFromGapRequest {
  property_id: string;
  title?: string;
  author_name?: string;
}

export interface GenerateBriefFromGapResponse {
  brief: Record<string, unknown>;
  draft_id: string;
  gap_id: string;
  target_keyword: string;
}

export interface LocalBusinessDto {
  id: string;
  user_id: string;
  property_id: string | null;
  business_name: string;
  category: string | null;
  address: string | null;
  phone: string | null;
  website: string | null;
  google_business_profile_url: string | null;
  rating: number | null;
  review_count: number;
  created_at: string;
  updated_at: string;
}

export interface LocalCitationDto {
  id: string;
  local_business_id: string;
  directory: string;
  url: string | null;
  business_name_on_listing: string | null;
  address_on_listing: string | null;
  phone_on_listing: string | null;
  status: string;
  notes: string | null;
  checked_at: string;
}

export interface LocalRankingDto {
  id: string;
  local_business_id: string;
  keyword: string;
  map_pack_position: number | null;
  organic_position: number | null;
  captured_at: string;
}

export interface NAPConsistencyDto {
  total_citations: number;
  consistent: number;
  inconsistent: number;
  missing: number;
  consistency_pct: number;
}

export interface CreateLocalBusinessRequest {
  business_name: string;
  category?: string | null;
  address?: string | null;
  phone?: string | null;
  website?: string | null;
  google_business_profile_url?: string | null;
  rating?: number | null;
  review_count?: number;
  property_id?: string | null;
}

export interface UpdateLocalBusinessRequest {
  category?: string | null;
  address?: string | null;
  phone?: string | null;
  website?: string | null;
  google_business_profile_url?: string | null;
  rating?: number | null;
  review_count?: number;
}

export interface AddCitationRequest {
  directory: string;
  url?: string | null;
  business_name_on_listing?: string | null;
  address_on_listing?: string | null;
  phone_on_listing?: string | null;
  status?: string;
  notes?: string | null;
}

export interface AddRankingRequest {
  keyword: string;
  map_pack_position?: number | null;
  organic_position?: number | null;
}

export interface ProductDto {
  id: string;
  property_id: string;
  url: string;
  sku: string | null;
  title: string | null;
  price: string | null;
  stock_status: string | null;
  schema_valid: boolean;
  last_checked: string;
}

export interface ProductChangeDto {
  id: string;
  product_id: string;
  field: string;
  old_value: string | null;
  new_value: string | null;
  detected_at: string;
}

export interface CreateProductRequest {
  property_id: string;
  url: string;
  sku?: string | null;
}

export interface AlertDto {
  id: string;
  user_id: string;
  alert_type: string;
  severity: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface ScheduleDto {
  id: string;
  user_id: string;
  property_id: string;
  property_name: string | null;
  frequency: string;
  enabled: boolean;
  last_run: string | null;
  next_run: string | null;
  created_at: string;
}

export interface UnreadCountDto {
  unread_count: number;
}

export interface DueScheduleDto {
  id: string;
  user_id: string;
  property_id: string;
  frequency: string;
}

export interface CreateScheduleRequest {
  property_id: string;
  frequency: string;
}

export interface UpdateScheduleRequest {
  frequency?: string;
  enabled?: boolean;
}

// Free Trial
export interface FreeAuditDto {
  id: string;
  target_url: string;
  status: string;
  health_score: number | null;
  seo_score: number | null;
  aeo_score: number | null;
  geo_score: number | null;
  wcag_score: number | null;
  pages_crawled: number;
  status_text: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface FreeAuditRequest {
  target_url: string;
}

export interface FreeTrialStatusDto {
  audits_used: number;
  audits_limit: number;
  trial_expires_at: string | null;
  can_audit: boolean;
}

// Reports
export interface ReportDto {
  id: string;
  audit_id: string;
  report_type: string;
  status: string;
  file_url: string | null;
  file_size: number | null;
  generated_at: string;
  download_count: number;
}

export interface CreateReportRequest {
  audit_id: string;
  report_type: string;
}

// Theme Settings
export interface ThemeSettingsDto {
  id: string;
  user_id: string;
  theme_mode: string;
  accent_color: string;
  glass_opacity: string;
  reduced_motion: boolean;
  font_size: string;
  updated_at: string;
}

export interface UpdateThemeSettingsRequest {
  theme_mode?: string;
  accent_color?: string;
  glass_opacity?: string;
  reduced_motion?: boolean;
  font_size?: string;
}
