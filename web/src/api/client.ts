/** Typed API client wrapping ProofFlow OpenAPI v1 endpoints (D14). */

export interface UserOut {
  id: string;
  role: "citizen" | "officer" | "admin";
  display_name: string;
  phone: string | null;
  email: string | null;
  department_id: string | null;
  department_name: string | null;
}

export interface AuthSessionOut {
  user: UserOut;
  csrf_token: string;
  expires_in_minutes: number;
}

export interface CaptureTokenOut {
  token_id: string;
  token: string;
  purpose: string;
  issue_id: string | null;
  issued_at: string;
  expires_at: string;
  ttl_seconds: number;
}

export interface PhotoAssetOut {
  id: string;
  display_url: string;
  mime_type: string;
  width: number;
  height: number;
  size_bytes: number;
  phash_hex: string;
  exif_present: boolean;
  privacy_processed: boolean;
}

export interface SignalResult {
  name: string;
  status: "pass" | "warn" | "fail" | "suspicious" | "info" | "pending";
  summary: string;
  measured: unknown;
  threshold: unknown;
}

export interface VerificationOut {
  id: string;
  claim_id: string;
  verdict: "verified" | "needs_review" | "suspicious";
  verified_subtype: string | null;
  reasons: string[];
  signals: Record<string, SignalResult>;
  thresholds: Record<string, number>;
  code_version: string;
  decided_by: string;
  decision_note: string | null;
  decided_at: string;
}

export interface ConfirmationOut {
  id: string;
  kind: string;
  citizen_name: string;
  note: string;
  photo_url: string | null;
  created_at: string;
}

export interface ReportOut {
  id: string;
  citizen_name: string;
  photo_url: string | null;
  latitude: number | null;
  longitude: number | null;
  note: string;
  received_at: string;
  captured_at_device: string | null;
  is_recurrence_report: boolean;
  submitted_offline: boolean;
}

export interface ClaimOut {
  id: string;
  issue_id: string;
  officer_id: string;
  officer_name: string;
  photo_url: string | null;
  latitude: number | null;
  longitude: number | null;
  note: string;
  claimed_at: string;
  captured_at_device: string | null;
  capture_token_status: string;
  est_cost: number;
  cost_source: string;
  latest_verification: VerificationOut | null;
  confirmations: ConfirmationOut[];
}

export interface EventOut {
  id: string;
  type: string;
  actor_role: string;
  actor_name: string;
  from_status: string | null;
  to_status: string | null;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface EscalationOut {
  id: string;
  issue_id: string;
  reference_code: string | null;
  kind: string;
  level: string;
  due_at: string;
  fired_at: string;
  message: string;
}

export interface AppealOut {
  id: string;
  claim_id: string;
  issue_id: string;
  officer_name: string;
  reason: string;
  status: string;
  created_at: string;
}

export interface IssueSummaryOut {
  id: string;
  reference_code: string;
  category: "pothole" | "drain_blockage" | "streetlight";
  title: string;
  latitude: number;
  longitude: number;
  ward_name: string;
  status: string;
  department_id: string;
  department_name: string;
  assigned_officer_id: string | null;
  assigned_officer_name: string | null;
  first_reported_at: string;
  verified_at: string | null;
  warranty_until: string | null;
  reopen_count: number;
  latest_verdict: string | null;
  latest_verified_subtype: string | null;
  before_photo_url: string | null;
  after_photo_url: string | null;
  est_cost: number;
  cost_source: string;
  is_overdue: boolean;
}

export interface IssueDetailOut extends IssueSummaryOut {
  description: string;
  triaged_at: string | null;
  assigned_at: string | null;
  closed_at: string | null;
  reports: ReportOut[];
  claims: ClaimOut[];
  events: EventOut[];
  escalations: EscalationOut[];
  appeals: AppealOut[];
  disclaimer: string;
}

export interface CreateIssueResultOut {
  issue: IssueDetailOut;
  recurrence_reopened: boolean;
  linked_existing: boolean;
  matched_distance_m: number | null;
}

export interface ReviewQueueItemOut {
  claim_id: string;
  issue_id: string;
  reference_code: string;
  title: string;
  category: string;
  ward_name: string;
  department_name: string;
  officer_name: string;
  verdict: string;
  reasons: string[];
  signals: Record<string, SignalResult>;
  thresholds: Record<string, number>;
  code_version: string;
  claimed_at: string;
  before_photo_url: string | null;
  after_photo_url: string | null;
  has_dispute: boolean;
  has_open_appeal: boolean;
}

export interface OfficerSummaryOut {
  id: string;
  display_name: string;
  email: string | null;
  department_id: string | null;
  department_name: string | null;
}

export interface PolicyOut {
  id: string;
  category: string;
  department_id: string;
  department_name: string;
  warranty_days: number;
  recurrence_radius_m: number;
  assign_deadline_h: number;
  resolve_deadline_h: number;
  confirmation_window_days: number;
  retention_days: number;
  configured_est_cost_inr: number;
  thresholds: Record<string, number>;
  updated_at: string;
}

export interface DashboardStatsOut {
  total_issues: number;
  verified_count: number;
  disputed_count: number;
  needs_review_count: number;
  suspicious_count: number;
  pending_count: number;
  monitoring_count: number;
  recurring_count: number;
  overdue_count: number;
  avg_hours_to_assign: number | null;
  avg_hours_to_resolve: number | null;
  median_hours_to_resolve: number | null;
  recurrence_rate_pct: number;
  dispute_rate_pct: number;
  estimated_verified_cost_inr: number;
  estimated_disputed_cost_inr: number;
  category_breakdown: Array<{
    category: string;
    total: number;
    verified: number;
    disputed: number;
    recurring: number;
    est_cost_inr: number;
  }>;
  cost_label: string;
}

export interface PublicTransparencyOut {
  ward_name: string;
  total_issues: number;
  verified_count: number;
  disputed_count: number;
  recurring_count: number;
  monitoring_count: number;
  estimated_verified_cost_inr: number;
  estimated_disputed_cost_inr: number;
  category_summary: Array<{
    category: string;
    total: number;
    verified: number;
    disputed: number;
    recurring: number;
    estimated_cost_inr: number;
  }>;
  disclaimer: string;
}

export interface HotspotFeature {
  type: "Feature";
  geometry: {
    type: "Polygon";
    coordinates: number[][][];
  };
  properties: {
    hex_id: string;
    count: number;
    density_per_km2: number;
    area_km2: number;
    recurring_count: number;
    reopen_total: number;
    categories: Record<string, number>;
    sample_refs: string[];
  };
}

export interface HotspotGeoJSON {
  type: "FeatureCollection";
  mode: string;
  hex_radius_m: number;
  hex_area_km2: number;
  total_issues: number;
  center?: [number, number];
  features: HotspotFeature[];
}

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[2]) : null;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const method = (init.method || "GET").toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = getCookie("pf_csrf");
    if (csrf) headers.set("X-CSRF-Token", csrf);
    if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
  }
  const resp = await fetch(`/api/v1${path}`, {
    ...init,
    headers,
    credentials: "include",
  });
  if (!resp.ok) {
    let message = `Request failed (${resp.status})`;
    try {
      const data = await resp.json();
      message = data.detail || data.message || message;
    } catch {
      // ignore non-json error bodies
    }
    throw new ApiError(resp.status, message);
  }
  return (await resp.json()) as T;
}

export const api = {
  // Auth
  requestOtp: (phone: string, consent_accepted: boolean) =>
    apiFetch<{ sent: boolean; expires_in_seconds: number; dev_otp_hint: string | null }>(
      "/auth/otp/request",
      { method: "POST", body: JSON.stringify({ phone, consent_accepted }) }
    ),
  verifyOtp: (phone: string, code: string, display_name?: string) =>
    apiFetch<AuthSessionOut>("/auth/otp/verify", {
      method: "POST",
      body: JSON.stringify({ phone, code, display_name, consent_accepted: true }),
    }),
  staffLogin: (email: string, password: string) =>
    apiFetch<AuthSessionOut>("/auth/staff/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => apiFetch<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  me: () => apiFetch<AuthSessionOut>("/auth/me"),

  // Media & capture tokens
  issueCaptureToken: (purpose: "report" | "claim" | "confirm" | "dispute", issue_id?: string) =>
    apiFetch<CaptureTokenOut>("/capture-tokens", {
      method: "POST",
      body: JSON.stringify({ purpose, issue_id }),
    }),
  uploadPhoto: (blob: Blob, filename: string, purpose: string, issueId?: string) => {
    const fd = new FormData();
    fd.append("file", blob, filename);
    fd.append("purpose", purpose);
    if (issueId) fd.append("issue_id", issueId);
    return apiFetch<PhotoAssetOut>("/media/upload", { method: "POST", body: fd });
  },

  // Issues & claims
  listIssues: (params?: { status?: string; category?: string; mine?: boolean; assigned_to_me?: boolean; recurring_only?: boolean }) => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.category) q.set("category", params.category);
    if (params?.mine) q.set("mine", "true");
    if (params?.assigned_to_me) q.set("assigned_to_me", "true");
    if (params?.recurring_only) q.set("recurring_only", "true");
    const qs = q.toString();
    return apiFetch<IssueSummaryOut[]>(`/issues${qs ? `?${qs}` : ""}`);
  },
  getIssue: (id: string) => apiFetch<IssueDetailOut>(`/issues/${id}`),
  createIssue: (payload: {
    category: "pothole" | "drain_blockage" | "streetlight";
    title: string;
    description: string;
    latitude: number;
    longitude: number;
    photo_asset_id?: string;
    capture_token?: string;
    captured_at_device?: string;
    submitted_offline?: boolean;
    consent_accepted: boolean;
  }) => apiFetch<CreateIssueResultOut>("/issues", { method: "POST", body: JSON.stringify(payload) }),
  assignIssue: (issueId: string, officer_id: string, note: string) =>
    apiFetch<IssueDetailOut>(`/issues/${issueId}/assign`, { method: "POST", body: JSON.stringify({ officer_id, note }) }),
  startWork: (issueId: string, note: string) =>
    apiFetch<IssueDetailOut>(`/issues/${issueId}/start-work`, { method: "POST", body: JSON.stringify({ note }) }),
  submitClaim: (
    issueId: string,
    payload: {
      photo_asset_id: string;
      capture_token?: string;
      latitude?: number;
      longitude?: number;
      captured_at_device?: string;
      note: string;
      est_cost?: number;
      cost_source?: "configured" | "authority_reported";
    }
  ) => apiFetch<IssueDetailOut>(`/issues/${issueId}/claims`, { method: "POST", body: JSON.stringify(payload) }),
  confirmOrDispute: (
    issueId: string,
    payload: { kind: "confirm" | "dispute" | "community_confirm"; note: string; photo_asset_id?: string; capture_token?: string }
  ) => apiFetch<IssueDetailOut>(`/issues/${issueId}/confirm`, { method: "POST", body: JSON.stringify(payload) }),
  submitAppeal: (issueId: string, claim_id: string, reason: string) =>
    apiFetch<IssueDetailOut>(`/issues/${issueId}/appeals`, { method: "POST", body: JSON.stringify({ claim_id, reason }) }),

  // Admin
  listOfficers: () => apiFetch<OfficerSummaryOut[]>("/admin/officers"),
  reviewQueue: () => apiFetch<ReviewQueueItemOut[]>("/admin/review-queue"),
  decideClaim: (claimId: string, decision: "accept" | "reject_reinspect", note: string) =>
    apiFetch<IssueDetailOut>(`/admin/claims/${claimId}/decision`, { method: "POST", body: JSON.stringify({ decision, note }) }),
  escalations: () => apiFetch<EscalationOut[]>("/admin/escalations"),
  scanEscalations: () => apiFetch<Record<string, number>>("/admin/escalations/scan", { method: "POST" }),
  listPolicies: () => apiFetch<PolicyOut[]>("/admin/policies"),
  updatePolicy: (policyId: string, payload: Partial<PolicyOut>) =>
    apiFetch<PolicyOut>(`/admin/policies/${policyId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  dashboard: (category?: string) =>
    apiFetch<DashboardStatsOut>(`/admin/dashboard${category ? `?category=${category}` : ""}`),

  // Public
  publicTransparency: () => apiFetch<PublicTransparencyOut>("/public/transparency"),
  hotspots: (mode: "recurring" | "unresolved" | "verified_resolved" | "all", hexRadiusM = 200) =>
    apiFetch<HotspotGeoJSON>(`/public/hotspots?mode=${mode}&hex_radius_m=${hexRadiusM}`),
};
