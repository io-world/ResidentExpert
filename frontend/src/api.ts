// The only module that talks to the server. Components never call fetch directly.
// Shapes mirror server/resident_expert/web_api.py, which is the source of truth.

export type Status = "verified" | "unverified";
export type ReviewLevel = "cautious" | "balanced" | "flexible";
export type LintSchedule = "off" | "daily" | "weekly" | "monthly";

export interface Me {
  name: string;
  roles: string[];
  can_read: boolean;
  can_propose: boolean;
  can_approve: boolean;
  can_direct_publish: boolean;
  is_admin: boolean;
  csrf: string;
  /** The team this expert belongs to, for example "Support". */
  team: string;
  /** The name an AI client lists this expert under, for example "support-expert". */
  connection: string;
  /** The sample pack this expert was filled from, or "" for a real one. */
  sample: string;
}

export interface HomeSummary {
  total_pages: number;
  waiting?: number;
  unverified_pages?: number;
  review_before_publishing?: boolean;
  review_level?: ReviewLevel;
}

export interface PageSummary {
  path: string;
  id: string;
  title: string;
  type: string;
  description: string;
  topics: string[];
  status: Status;
  critical: boolean;
}

export interface WikiPage extends PageSummary {
  aliases: string[];
  sources: string[];
  last_verified_by: string | null;
  last_verified_at: string | null;
  updated: string;
  body: string;
}

export interface MyProposal {
  proposal_id: number;
  title: string;
  /** Waiting: not live yet. Live: anyone can read it. */
  status: "waiting" | "live" | "rejected" | "withdrawn";
  /** For a live proposal: whether a second person has checked its pages. */
  page_status: Status | null;
  decision_reason: string | null;
}

export interface WaitingProposal {
  proposal_id: number;
  title: string;
  proposed_by: string;
  created_at: string;
  pages: number;
  rules_fired: string[];
  rating: string | null;
  going_stale: boolean;
  changed_since_review: boolean;
  you_can_publish: boolean;
}

export interface ChangeLine {
  kind: "added" | "removed" | "same";
  text: string;
}

export interface ProposalView {
  proposal_id: number;
  title: string;
  proposed_by: string;
  source: string;
  rules_fired: string[];
  rating: string | null;
  rating_reason: string | null;
  changed_since_review: boolean;
  is_your_own: boolean;
  changes: { path: string; action: string; type: string; title: string; lines: ChangeLine[] }[];
}

export interface UnverifiedPage {
  path: string;
  title: string;
  type: string;
  updated: string;
  you_can_verify: boolean;
}

export interface Settings {
  review_before_publishing: boolean;
  review_level: ReviewLevel;
  critical_types: string[];
  watch_words: string[];
  max_pages_touched: number;
  rubric_prompt: string;
  quick_lint: boolean;
  deep_lint_schedule: LintSchedule;
  stale_after_days: number;
}

export interface SettingsView {
  settings: Settings;
  /** What each setting starts as, so the page can mark the default choice. */
  defaults: Settings;
  review_levels: ReviewLevel[];
  lint_schedules: LintSchedule[];
  page_types: string[];
}

export interface AuditEntry {
  id: number;
  at: string;
  actor_name: string;
  action: string;
  detail: Record<string, unknown>;
}

export interface SkillRun {
  id: number;
  at: string;
  skill: "ingest" | "lint";
  /** For lint: "quick" or "deep". Empty for ingest. */
  mode: string;
  started_by: string;
  reason: string;
  subject: string;
  model: string;
  ok: boolean;
  outcome: string;
  duration_ms: number;
}

export interface LintFinding {
  id: number;
  kind: string;
  kind_label: string;
  path: string;
  message: string;
  /** "code" for the fixed checks, "ai" for the ones that need judgment. */
  source: "code" | "ai";
  first_seen: string;
  last_seen: string;
  page_exists: boolean;
}

export interface LintReport {
  findings: LintFinding[];
  check_first: { path: string; title: string; type: string; updated: string; critical: boolean; why: string }[];
  last_quick: SkillRun | null;
  last_deep: SkillRun | null;
  quick_lint: boolean;
  deep_lint_schedule: LintSchedule;
  ai_checks: boolean;
  can_dismiss: boolean;
}

export interface TokenRow {
  name: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
}

export interface Report {
  /** The model the server uses to write pages. */
  model: string;
  /** False for the stand-in model, which calls no AI and spends nothing. */
  counts_tokens: boolean;
  tokens: { periods: TokenRow[]; by_purpose: TokenRow[]; by_model: TokenRow[]; by_day: TokenRow[] };
  knowledge: {
    pages: number;
    verified: number;
    unverified: number;
    waiting: number;
    live: number;
    rejected: number;
    open_findings: number;
  };
}

/** The server refused: signed out, not allowed, or the request was wrong. */
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

let csrf = "";

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET") {
    headers["Content-Type"] = "application/json";
    headers["X-CSRF-Token"] = csrf;
  }
  const reply = await fetch(path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await reply.json().catch(() => ({}));
  if (!reply.ok) {
    const reason = reply.status === 401 ? "You are signed out." : data.reason || "Something went wrong.";
    throw new ApiError(reply.status, reason);
  }
  return data as T;
}

export const api = {
  async me(): Promise<Me> {
    const me = await request<Me>("GET", "/api/me");
    csrf = me.csrf;
    return me;
  },
  logout: () => request<{ redirect: string }>("POST", "/api/logout"),
  home: () => request<HomeSummary>("GET", "/api/home"),
  pages: () => request<{ pages: PageSummary[]; page_types: string[] }>("GET", "/api/pages"),
  page: (path: string) => request<WikiPage>("GET", `/api/page?path=${encodeURIComponent(path)}`),
  myProposals: () => request<{ proposals: MyProposal[] }>("GET", "/api/proposals/mine"),
  withdraw: (id: number) => request<unknown>("POST", `/api/proposals/${id}/withdraw`),
  approvals: () => request<{ proposals: WaitingProposal[] }>("GET", "/api/approvals"),
  approval: (id: number) => request<ProposalView>("GET", `/api/approvals/${id}`),
  publish: (id: number) => request<{ status: string }>("POST", `/api/approvals/${id}/publish`),
  reject: (id: number, reason: string) => request<unknown>("POST", `/api/approvals/${id}/reject`, { reason }),
  unverified: () => request<{ pages: UnverifiedPage[] }>("GET", "/api/unverified"),
  verify: (path: string) => request<unknown>("POST", "/api/verify", { path }),
  settings: () => request<SettingsView>("GET", "/api/settings"),
  saveSettings: (changes: Partial<Settings>) => request<SettingsView>("PUT", "/api/settings", changes),
  audit: () => request<{ entries: AuditEntry[] }>("GET", "/api/audit"),
  lint: () => request<LintReport>("GET", "/api/lint"),
  runLint: () => request<LintReport>("POST", "/api/lint/run"),
  dismissFinding: (id: number, reason: string) =>
    request<LintReport>("POST", `/api/lint/${id}/dismiss`, { reason }),
  report: () => request<Report>("GET", "/api/report"),
  runs: () => request<{ runs: SkillRun[]; lint_built: boolean }>("GET", "/api/runs"),
};
