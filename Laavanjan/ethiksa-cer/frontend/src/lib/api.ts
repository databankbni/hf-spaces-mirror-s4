/**
 * Typed API client for the ethiksa-cer backend.
 *
 * All requests are sent to NEXT_PUBLIC_API_URL (defaults to http://localhost:8000).
 * When NEXT_PUBLIC_API_KEY is set every request includes the X-API-Key header so
 * it passes the backend ApiKeyMiddleware.
 */

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const API_KEY = process.env.NEXT_PUBLIC_API_KEY;

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

// ---------------------------------------------------------------------------
// Request helper
// ---------------------------------------------------------------------------

function buildHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json", ...extra };
  const token = typeof window !== "undefined" ? sessionStorage.getItem("ethiksa_session") : null;
  if (token) headers.Authorization = `Bearer ${token}`;
  if (API_KEY) {
    headers["X-API-Key"] = API_KEY;
  }
  return headers;
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: {
      ...buildHeaders(),
      ...(init.headers as Record<string, string> | undefined),
    },
  });
  if (!res.ok) {
    let detail: string;
    try {
      const body = await res.json();
      detail = body?.detail ?? res.statusText;
    } catch {
      detail = res.statusText;
    }
    throw new ApiError(detail, res.status);
  }
  // 204 No Content
  if (res.status === 204) return undefined as unknown as T;
  return res.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// Request / response types
// ---------------------------------------------------------------------------

export interface ProjectCreate {
  name: string;
  github_url?: string;
  assurance_level: string;
  assessment_answers?: Record<string, unknown>;
  uses_genai: boolean;
  uses_rel_ai: boolean;
  vulnerable_users: boolean;
  rights_affecting: boolean;
  regulated_sector: boolean;
  cross_border_transfer: boolean;
  jurisdiction?: string;
  user_facing: boolean;
}

export interface ProjectRead {
  id: string;
  owner_id: string | null;
  name: string;
  github_url: string | null;
  assurance_level: string;
  assessment_answers: Record<string, unknown> | null;
  uses_genai: boolean;
  uses_rel_ai: boolean;
  vulnerable_users: boolean;
  rights_affecting: boolean;
  regulated_sector: boolean;
  cross_border_transfer: boolean;
  jurisdiction: string | null;
  user_facing: boolean;
  registry_version: string;
  plan: string;  // "free" | "pro"
  created_at: string;
  updated_at: string;
}

export interface FeatureFlagRead {
  name: string;
  label: string;
  description: string | null;
  enabled_for_free: boolean;
  enabled_for_pro: boolean;
  updated_at: string | null;
}

export interface AdminProjectRead {
  id: string;
  name: string;
  github_url: string | null;
  plan: string;
  created_at: string;
  owner_email: string | null;
  scan_count: number;
  latest_scan_status: string | null;
}

export interface UserRead {
  id: string;
  name: string;
  email: string;
  role: "user" | "reviewer" | "admin";
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface LoginResponse { access_token: string; token_type: string; user: UserRead }
export interface AdminScanRead { id: string; project_id: string; project_name: string; owner_email: string | null; status: string; created_at: string; completed_at: string | null }
export interface PendingReviewRead { scan_id: string; project_name: string; control_id: string; outcome: string }
export interface AdminAuditRead { id: string; admin_user_id: string; action: string; target_type: string; target_id: string | null; details: string | null; created_at: string }

export interface TokenUsageTotals {
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  total_calls: number;
  cache_hits: number;
  cache_hit_rate: number;
}

export interface TokenUsageMonthly {
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  total_calls: number;
}

export interface ModelTotal {
  input_tokens: number;
  output_tokens: number;
  calls: number;
  cache_hits: number;
  cost_usd: number;
}

export interface DailyUsage {
  date: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  total_calls: number;
}

export interface ScanTokenSummary {
  scan_id: string;
  project_name: string;
  created_at: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  total_calls: number;
  cache_hits: number;
  model_breakdown: Record<string, number>;
}

export interface TokenUsageStats {
  totals: TokenUsageTotals;
  this_month: TokenUsageMonthly;
  model_totals: Record<string, ModelTotal>;
  daily_usage: DailyUsage[];
  per_scan: ScanTokenSummary[];
}

export interface ScanTokenUsageEvent {
  control_id: string;
  stage: string;
  prompt_kind: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cache_hit: boolean;
  cost_usd: number;
  created_at: string;
}

export interface ChangedFile {
  path: string;
  status: "modified" | "added" | "deleted";
}

export interface ScanRead {
  id: string;
  project_id: string;
  status: string;
  cache_mode: "fresh" | "full_cache_hit" | "incremental" | null;
  celery_task_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  // Incremental re-scan diff. null when this was a full (first) scan.
  changed_files: ChangedFile[] | null;
  cer_observability_summary: Record<string, number> | null;
}

export interface ControlResultRead {
  id: string;
  scan_id: string;
  control_id: string;
  outcome: string;
  evidence: Record<string, unknown> | null;
  explanation: string | null;
  remediation: string | null;
  student_summary: string | null;
  what_is_present: string | null;
  what_is_missing: string | null;
  deterministic_explanation: string | null;
  doc_classification: string | null;
  llm_outcome: string | null;
  llm_confidence: number | null;
  llm_evidence: Record<string, unknown> | null;
  llm_reasoning: string | null;
  review_status?: string; // auto | pending_review | confirmed | overridden
  final_outcome?: string | null;
  reviewer?: string | null;
  reviewer_note?: string | null;
  reviewed_at?: string | null;
  created_at: string;
}

export interface ReviewSubmit {
  decision: "confirm" | "override";
  final_outcome?: string | null;
  reviewer?: string | null;
  note?: string | null;
}

export interface PendingReviewScanRead {
  id: string;
  project_id: string;
  project_name: string;
  status: string;
  cache_mode: "fresh" | "full_cache_hit" | "incremental" | null;
  created_at: string;
  completed_at: string | null;
  pending_count: number;
}

export interface AuditLogRead {
  id: string;
  scan_id: string;
  stage: string;
  event: string;
  payload: Record<string, unknown> | null;
  recorded_at: string;
}

export interface SupplementRead {
  id: string;
  scan_id: string;
  control_id: string;
  supplement_prompt: string;
  artefact_type_expected: string;
  declared_path: string | null;
  existence_check_result: string;
  status_after_supplement: string;
  completed_at: string | null;
  created_at: string;
}

export interface ControlRead {
  id: string;
  control_id: string;
  title: string;
  pillar: string;
  tier: number;
  description: string | null;
  applies_to_genai: boolean;
  applies_to_reliability: boolean;
  auto: boolean;
  plugins: string[];
  conditions: string[];
  cer_observability?: string | null;
  supplement_prompt?: string | null;
  artefact_type_expected?: string | null;
}

export interface ControlHistoryEntry {
  version: number;        // 1-based, oldest first
  scan_id: string;
  completed_at: string;
  commit_sha: string | null;
  result: ControlResultRead | null;  // null when control had no result in this scan
}

export interface ConditionChallengeRead {
  id: string;
  scan_id: string;
  control_id: string;
  condition_name: string;
  user_email: string;
  message: string;
  status: "pending" | "accepted" | "dismissed";
  reviewer_note: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface ConditionChallengeCreate {
  control_id: string;
  condition_name: string;
  message: string;
}

export interface ChallengeReview {
  decision: "accepted" | "dismissed";
  note?: string | null;
  overridden_present?: boolean | null;
}

export interface ConditionOverrideRead {
  id: string;
  scan_id: string;
  control_id: string;
  condition_name: string;
  challenge_id: string;
  overridden_present: boolean;
  reviewer_name: string;
  note: string | null;
  created_at: string;
}

export interface ConditionOverrideCreate {
  overridden_present: boolean;
  note?: string | null;
}

export interface ControlWrite {
  title: string;
  pillar: string;
  tier: number;
  description?: string | null;
  applies_to_genai: boolean;
  applies_to_reliability: boolean;
  auto: boolean;
  plugins: string[];
  conditions: string[];
  cer_observability?: string | null;
  supplement_prompt?: string | null;
  artefact_type_expected?: string | null;
}

// ---------------------------------------------------------------------------
// API client
// ---------------------------------------------------------------------------

export const apiClient = {
  // Projects
  createProject: (data: ProjectCreate): Promise<ProjectRead> =>
    apiFetch("/api/v1/projects/", { method: "POST", body: JSON.stringify(data) }),

  listProjects: (): Promise<ProjectRead[]> => apiFetch("/api/v1/projects/"),

  getProject: (projectId: string): Promise<ProjectRead> =>
    apiFetch(`/api/v1/projects/${projectId}`),

  deleteProject: (projectId: string): Promise<void> =>
    apiFetch(`/api/v1/projects/${projectId}`, { method: "DELETE" }),

  // Scans
  createScan: (projectId: string, allowCache = true): Promise<ScanRead> =>
    apiFetch("/api/v1/scans/", { method: "POST", body: JSON.stringify({ project_id: projectId, allow_cache: allowCache }) }),

  getScan: (scanId: string): Promise<ScanRead> => apiFetch(`/api/v1/scans/${scanId}`),

  listScans: (projectId?: string): Promise<ScanRead[]> =>
    apiFetch(`/api/v1/scans/${projectId ? `?project_id=${projectId}` : ""}`),

  // Reports
  getFindings: (scanId: string): Promise<ControlResultRead[]> =>
    apiFetch(`/api/v1/reports/${scanId}/findings`),

  getAuditLog: (scanId: string): Promise<AuditLogRead[]> =>
    apiFetch(`/api/v1/reports/${scanId}/audit`),

  submitReview: (scanId: string, controlId: string, body: ReviewSubmit): Promise<ControlResultRead> =>
    apiFetch(`/api/v1/reports/${scanId}/controls/${controlId}/review`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  getControlHistory: (scanId: string, controlId: string): Promise<ControlHistoryEntry[]> =>
    apiFetch(`/api/v1/reports/${scanId}/control/${encodeURIComponent(controlId)}/history`),

  listPendingReviewScans: (): Promise<PendingReviewScanRead[]> =>
    apiFetch("/api/v1/reports/pending-review-scans"),

  // Feature flags (project-scoped)
  getProjectFeatures: (projectId: string): Promise<Record<string, boolean>> =>
    apiFetch(`/api/v1/projects/${projectId}/features`),

  // Authentication
  login: (email: string, password: string): Promise<LoginResponse> =>
    apiFetch("/api/v1/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  me: (): Promise<UserRead> => apiFetch("/api/v1/auth/me"),
  logout: (): Promise<void> => apiFetch("/api/v1/auth/logout", { method: "POST" }),

  // Administrator endpoints use the logged-in bearer session.
  adminListFeatures: (): Promise<FeatureFlagRead[]> => apiFetch("/api/v1/admin/features"),
  adminUpdateFeature: (name: string, patch: { enabled_for_free?: boolean; enabled_for_pro?: boolean }): Promise<FeatureFlagRead> =>
    apiFetch(`/api/v1/admin/features/${name}`, { method: "PATCH", body: JSON.stringify(patch) }),
  adminListProjects: (): Promise<AdminProjectRead[]> => apiFetch("/api/v1/admin/projects"),
  adminUpdateProjectPlan: (projectId: string, plan: string): Promise<AdminProjectRead> =>
    apiFetch(`/api/v1/admin/projects/${projectId}/plan`, { method: "PATCH", body: JSON.stringify({ plan }) }),
  adminDeleteProject: (projectId: string): Promise<void> =>
    apiFetch(`/api/v1/admin/projects/${projectId}`, { method: "DELETE" }),
  adminDeleteScan: (scanId: string): Promise<void> =>
    apiFetch(`/api/v1/admin/scans/${scanId}`, { method: "DELETE" }),
  adminListUsers: (): Promise<UserRead[]> => apiFetch("/api/v1/admin/users"),
  adminCreateUser: (payload: { name: string; email: string; password: string; role: string }): Promise<UserRead> =>
    apiFetch("/api/v1/admin/users", { method: "POST", body: JSON.stringify(payload) }),
  adminUpdateUser: (userId: string, patch: { role?: string; is_active?: boolean }): Promise<UserRead> =>
    apiFetch(`/api/v1/admin/users/${userId}`, { method: "PATCH", body: JSON.stringify(patch) }),
  adminDeleteUser: (userId: string): Promise<void> =>
    apiFetch(`/api/v1/admin/users/${userId}`, { method: "DELETE" }),
  adminResetPassword: (userId: string, newPassword: string): Promise<void> =>
    apiFetch(`/api/v1/admin/users/${userId}/password`, {
      method: "PATCH",
      body: JSON.stringify({ new_password: newPassword }),
    }),
  adminListScans: (): Promise<AdminScanRead[]> => apiFetch("/api/v1/admin/scans"),
  adminPendingReviews: (): Promise<PendingReviewRead[]> => apiFetch("/api/v1/admin/pending-reviews"),
  adminAudit: (): Promise<AdminAuditRead[]> => apiFetch("/api/v1/admin/audit"),
  adminTokenUsage: (): Promise<TokenUsageStats> => apiFetch("/api/v1/admin/token-usage"),
  adminScanTokenUsage: (scanId: string): Promise<ScanTokenUsageEvent[]> =>
    apiFetch(`/api/v1/admin/token-usage/${scanId}`),
  // Controls
  listControls: (): Promise<ControlRead[]> =>
    apiFetch("/api/v1/controls/", { cache: "no-store" }),

  createControl: (controlId: string, data: ControlWrite): Promise<ControlRead> =>
    apiFetch(`/api/v1/controls/${controlId}`, { method: "POST", body: JSON.stringify(data) }),

  updateControl: (controlId: string, data: ControlWrite): Promise<ControlRead> =>
    apiFetch(`/api/v1/controls/${controlId}`, { method: "PUT", body: JSON.stringify(data) }),

  deleteControl: (controlId: string): Promise<void> =>
    apiFetch(`/api/v1/controls/${controlId}`, { method: "DELETE" }),

  getRegistryInfo: (): Promise<{ file: string; version: string }> =>
    apiFetch("/api/v1/controls/info"),

  // All scans (no filter = all projects)
  listAllScans: (): Promise<ScanRead[]> =>
    apiFetch("/api/v1/scans/"),

  // Condition challenges
  getChallenges: (scanId: string): Promise<ConditionChallengeRead[]> =>
    apiFetch(`/api/v1/reports/${scanId}/challenges`),

  submitChallenge: (scanId: string, body: ConditionChallengeCreate): Promise<ConditionChallengeRead> =>
    apiFetch(`/api/v1/reports/${scanId}/challenges`, { method: "POST", body: JSON.stringify(body) }),

  reviewChallenge: (scanId: string, challengeId: string, body: ChallengeReview): Promise<ConditionChallengeRead> =>
    apiFetch(`/api/v1/reports/${scanId}/challenges/${challengeId}`, { method: "PATCH", body: JSON.stringify(body) }),

  // Condition overrides
  getOverrides: (scanId: string): Promise<ConditionOverrideRead[]> =>
    apiFetch(`/api/v1/reports/${scanId}/overrides`),

  createOverride: (scanId: string, challengeId: string, body: ConditionOverrideCreate): Promise<ConditionOverrideRead> =>
    apiFetch(`/api/v1/reports/${scanId}/challenges/${challengeId}/override`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  // Supplement
  getSupplements: (scanId: string): Promise<SupplementRead[]> =>
    apiFetch(`/api/v1/scans/${scanId}/supplement`),

  submitSupplement: (scanId: string, controlId: string, declaredPath: string | null): Promise<SupplementRead> =>
    apiFetch(`/api/v1/scans/${scanId}/supplement/${controlId}`, {
      method: "PATCH",
      body: JSON.stringify({ declared_path: declaredPath || null }),
    }),
};
