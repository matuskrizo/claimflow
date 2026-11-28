// Types mirror backend/claimflow/schemas.py. Keep them in sync (or generate from /openapi.json).

export type Route =
  | "fast_track"
  | "motor_claims"
  | "property_claims"
  | "liability_claims"
  | "travel_claims"
  | "health_claims"
  | "senior_adjuster"
  | "special_investigation"
  | "manual_review";

export interface FieldCheck {
  field: string;
  value: string | null;
  evidence: string | null;
  verified: boolean;
}

export interface LLMCall {
  step: string;
  provider: string;
  model: string;
  prompt_version: string;
  input_tokens: number;
  output_tokens: number;
  latency_ms: number;
  cost_usd: number;
  ok: boolean;
  error: string | null;
}

export interface Claim {
  id: string;
  filename: string;
  created_at: string;
  status: "processed" | "failed" | "reviewed";
  extraction: Record<string, unknown> | null;
  field_checks: FieldCheck[];
  classification: {
    line_of_business: string;
    urgency: "low" | "normal" | "high";
    fraud_signals: string[];
    rationale: string;
    confidence: number;
  } | null;
  summary: { summary_sk: string; key_facts: string[] } | null;
  routing: { route: Route; reasons: string[]; needs_human_review: boolean; rule?: string | null } | null;
  pii_redactions: Record<string, number>;
  llm_calls: LLMCall[];
  total_cost_usd: number;
  total_latency_ms: number;
  errors: string[];
  review: { reviewer: string; approved_route: Route; comment: string | null } | null;
}

export interface ClaimListItem {
  id: string;
  filename: string;
  created_at: string;
  status: string;
  route: Route | null;
  needs_review: boolean;
  line_of_business: string | null;
  urgency: string | null;
  claimant_name: string | null;
  estimated_amount: number | null;
  reviewed: boolean;
}

export interface Metrics {
  claims_total: number;
  claims_by_route: Record<string, number>;
  human_review_rate: number | null;
  failed_claims: number;
  total_cost_usd: number;
  avg_cost_per_claim_usd: number | null;
  steps: Record<
    string,
    {
      calls: number;
      error_rate: number;
      latency_p50_ms: number | null;
      latency_p95_ms: number | null;
      avg_cost_usd: number;
    }
  >;
}

export interface EvalFailure {
  id: string;
  wrong_fields: string[];
  route: string;
  errors: string[];
  // Present in reports written after the failure details were added to run_evals.py.
  reasons?: string[];
  unverified?: { field: string; value: string | null; quote: string | null }[];
}

export interface EvalRun {
  provider: string;
  timestamp: string;
  cases: number;
  prompts: Record<string, string>;
  metrics: Record<string, number | null>;
  field_accuracy_by_template: Record<string, number | null>;
  failures: EvalFailure[];
}

// Routing rules from backend/claimflow/routing_rules.toml (GET /api/rules).
export interface RuleCondition {
  reason: string;
  missing_required: boolean | null;
  unverified: boolean | null;
  fraud_signals: boolean | null;
  amount_min: number | null;
  amount_max: number | null;
  line_of_business: string[] | null;
  injuries: boolean | null;
  policy_found: boolean | null;
  policy_covers_line: boolean | null;
  incident_before_policy_start: boolean | null;
  policy_age_days_max: number | null;
}

export interface Rule {
  name: string;
  route: Route | "by_line";
  human_review: boolean;
  when: RuleCondition[];
}

export interface RuleSet {
  required_fields: string[];
  rules: Rule[];
  queues: Record<string, Route>;
}

export interface Health {
  status: string;
  version: string;
  llm_provider: string;
  prompts: Record<string, string>;
}

/** Fetch a PDF and return an object URL for an <iframe>; throws with the API's Slovak message. */
export async function fetchPdf(path: string): Promise<string> {
  const res = await fetch(path);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return URL.createObjectURL(await res.blob());
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  listClaims: () => request<ClaimListItem[]>("/api/claims"),
  getClaim: (id: string) => request<Claim>(`/api/claims/${id}`),
  metrics: () => request<Metrics>("/api/metrics"),
  evals: () => request<{ runs: Record<string, EvalRun> }>("/api/evals"),
  health: () => request<Health>("/api/health"),
  rules: () => request<RuleSet>("/api/rules"),
  documentUrl: (id: string) => `/api/claims/${id}/document`,
  policyUrl: (number: string) => `/api/policies/${encodeURIComponent(number)}`,
  uploadClaim: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<Claim>("/api/claims", { method: "POST", body });
  },
  reviewClaim: (id: string, review: { reviewer: string; approved_route: Route; comment?: string }) =>
    request<Claim>(`/api/claims/${id}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(review),
    }),
};
