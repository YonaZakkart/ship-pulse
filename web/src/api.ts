import type { Locale } from "./i18n";

export interface Finding {
  code: string;
  kind: "fix" | "maintenance";
  title: string;
  explanation: string;
  evidence: { metric: string; value: number }[];
  snippet: { language: string; code: string; scope: string };
  priority?: "high" | "medium" | "low";
  simple?: {
    title: string;
    meaning: string;
    action: string;
    check: string;
  } | null;
}
export interface Report {
  kind: "audit" | "inspection";
  final_url: string;
  requests_used: number;
  final_headers: Record<string, string>;
  tls: {
    verified: boolean | null;
    expires_at: string | null;
    days_remaining: number | null;
  };
  measurements: null | {
    requested_samples: number;
    samples_collected: number;
    p50_ms: number | null;
    p95_ms: number | null;
    max_ms: number | null;
    error_rate: number | null;
    status_counts: Record<string, number>;
    partial: boolean;
    body_limited_samples?: number;
    stop_reason: "complete" | "deadline" | "request_budget";
  };
  diagnosis: null | {
    score: number;
    grade: string | null;
    provisional: boolean;
    mode: "deterministic";
    scoring_version: string;
    findings: Finding[];
    summary?: { checked: string; assessment: string; caveat: string } | null;
  };
}
export interface AuditJob {
  id: string;
  url: string;
  locale: Locale;
  status: "queued" | "running" | "completed" | "failed";
  stage: "validating" | "inspecting" | "measuring" | "diagnosing";
  result: Report | null;
  error: { code: string } | null;
  retryAfter?: number;
  progress?: {
    samples_completed: number;
    samples_target: number;
    requests_used: number;
    request_limit: number;
  } | null;
}

export class ApiError extends Error {
  constructor(
    public readonly code: string,
    public readonly retryAfter = 0,
  ) {
    super(code);
    this.name = "ApiError";
  }
}

export function validPublicUrl(value: string): boolean {
  try {
    const input = value.trim();
    if (
      // biome-ignore lint/suspicious/noControlCharactersInRegex: reject URL controls before parsing
      /[\\\u0000-\u0020\u007f#]/.test(input) ||
      /^https:\/\/[^/?#]*@/i.test(input)
    )
      return false;
    const url = new URL(input);
    return (
      url.protocol === "https:" &&
      (!url.port || url.port === "443") &&
      !url.username &&
      !url.password &&
      url.hostname.includes(".") &&
      !url.hostname.includes(":") &&
      !/^\d+(\.\d+){3}$/.test(url.hostname) &&
      url.href.length <= 2048
    );
  } catch {
    return false;
  }
}

const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const numeric = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);
const optionalNumber = (value: unknown) => value === null || numeric(value);
const text = (value: unknown): value is string => typeof value === "string";
const textFields = (value: unknown, keys: string[]): boolean =>
  record(value) && keys.every((key) => text(value[key]));
const idPattern = /^[\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12}$/i;
const grades = [
  "Production Ready",
  "Needs Caching",
  "Bottleneck Detected",
  "Critical",
  "Review Recommended",
];

function parseReport(value: unknown): Report {
  if (
    !record(value) ||
    !text(value.final_url) ||
    !numeric(value.requests_used) ||
    value.requests_used < 0 ||
    value.requests_used > 20
  )
    throw new ApiError("invalid_response");
  if (value.kind === "inspection")
    return {
      kind: "inspection",
      final_url: value.final_url,
      requests_used: value.requests_used,
      final_headers: {},
      tls: { verified: null, expires_at: null, days_remaining: null },
      measurements: null,
      diagnosis: null,
    };
  if (
    value.kind !== "audit" ||
    !record(value.measurements) ||
    !record(value.diagnosis) ||
    !record(value.tls) ||
    !record(value.final_headers)
  )
    throw new ApiError("invalid_response");
  const m = value.measurements;
  const d = value.diagnosis;
  const tls = value.tls;
  if (
    m.body_limited_samples !== undefined &&
    (!numeric(m.body_limited_samples) ||
      !Number.isInteger(m.body_limited_samples) ||
      m.body_limited_samples < 0 ||
      !numeric(m.samples_collected) ||
      m.body_limited_samples > m.samples_collected)
  )
    throw new ApiError("invalid_response");
  if (
    d.summary != null &&
    !textFields(d.summary, ["checked", "assessment", "caveat"])
  )
    throw new ApiError("invalid_response");
  if (
    !numeric(m.samples_collected) ||
    !numeric(m.requested_samples) ||
    !optionalNumber(m.p50_ms) ||
    !optionalNumber(m.p95_ms) ||
    !optionalNumber(m.max_ms) ||
    !optionalNumber(m.error_rate) ||
    !record(m.status_counts) ||
    !Object.entries(m.status_counts).every(
      ([status, count]) =>
        /^\d{3}$/.test(status) && numeric(count) && count >= 0,
    ) ||
    typeof m.partial !== "boolean" ||
    !["complete", "deadline", "request_budget"].includes(
      String(m.stop_reason),
    ) ||
    !numeric(d.score) ||
    d.score < 0 ||
    d.score > 100 ||
    typeof d.provisional !== "boolean" ||
    !(d.grade === null || grades.includes(String(d.grade))) ||
    d.mode !== "deterministic" ||
    !text(d.scoring_version) ||
    !Array.isArray(d.findings) ||
    d.findings.length !== 3 ||
    !(tls.verified === null || typeof tls.verified === "boolean") ||
    !optionalNumber(tls.days_remaining) ||
    !(
      tls.expires_at === null ||
      (text(tls.expires_at) && Number.isFinite(Date.parse(tls.expires_at)))
    ) ||
    !Object.values(value.final_headers).every(text)
  )
    throw new ApiError("invalid_response");
  for (const f of d.findings) {
    if (
      !record(f) ||
      !text(f.code) ||
      !text(f.title) ||
      !text(f.explanation) ||
      !["fix", "maintenance"].includes(String(f.kind)) ||
      !Array.isArray(f.evidence) ||
      f.evidence.length < 1 ||
      f.evidence.length > 4 ||
      !f.evidence.every(
        (e: unknown) => record(e) && text(e.metric) && numeric(e.value),
      ) ||
      !record(f.snippet) ||
      !text(f.snippet.language) ||
      !text(f.snippet.code) ||
      !text(f.snippet.scope)
    )
      throw new ApiError("invalid_response");
    if (
      (f.priority !== undefined &&
        !["high", "medium", "low"].includes(String(f.priority))) ||
      (f.simple != null &&
        !textFields(f.simple, ["title", "meaning", "action", "check"]))
    )
      throw new ApiError("invalid_response");
  }
  // The fields used by the UI have been checked at the network boundary.
  return value as unknown as Report;
}

function parseJob(value: unknown): AuditJob {
  if (
    !record(value) ||
    !text(value.id) ||
    !idPattern.test(value.id) ||
    !text(value.url) ||
    !["en", "es"].includes(String(value.locale)) ||
    !["queued", "running", "completed", "failed"].includes(
      String(value.status),
    ) ||
    !["validating", "inspecting", "measuring", "diagnosing"].includes(
      String(value.stage),
    )
  )
    throw new ApiError("invalid_response");
  if (value.progress != null) {
    const p = value.progress;
    const integer = (item: unknown): item is number =>
      numeric(item) && Number.isInteger(item);
    if (
      !record(p) ||
      !integer(p.samples_completed) ||
      !integer(p.samples_target) ||
      !integer(p.requests_used) ||
      !integer(p.request_limit) ||
      p.samples_target < 1 ||
      p.samples_target > 20 ||
      p.samples_completed < 0 ||
      p.samples_completed > p.samples_target ||
      p.request_limit < 1 ||
      p.request_limit > 20 ||
      p.requests_used < p.samples_completed ||
      p.requests_used > p.request_limit
    )
      throw new ApiError("invalid_response");
  }
  const result = value.result ? parseReport(value.result) : null;
  const error =
    record(value.error) && text(value.error.code)
      ? { code: value.error.code }
      : null;
  if (
    (value.status === "completed" && !result) ||
    (value.status === "failed" && !error)
  )
    throw new ApiError("invalid_response");
  return { ...value, result, error } as unknown as AuditJob;
}

const base = (
  import.meta.env.VITE_API_BASE_URL || "https://ship-pulse-api.onrender.com"
).replace(/\/+$/, "");

function retryDelay(response: Response): number {
  const delay = Number(response.headers.get("retry-after"));
  return Number.isFinite(delay)
    ? Math.min(3600, Math.max(0, Math.ceil(delay)))
    : 0;
}

async function request(
  path: string,
  init: RequestInit,
  signal: AbortSignal,
  timeout: number,
): Promise<AuditJob> {
  const controller = new AbortController();
  const abort = () => controller.abort(signal.reason);
  if (signal.aborted) throw signal.reason;
  signal.addEventListener("abort", abort, { once: true });
  const timer = setTimeout(
    () => controller.abort(),
    Math.max(1, Math.min(70_000, timeout)),
  );
  try {
    const response = await fetch(base + path, {
      ...init,
      signal: controller.signal,
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
    });
    let body: unknown;
    try {
      body = await response.json();
    } catch {
      throw new ApiError(response.ok ? "invalid_response" : "network");
    }
    if (!response.ok) {
      const fallback =
        response.status === 404
          ? "not_found"
          : response.status === 429
            ? "rate_limited"
            : "internal_error";
      const code =
        record(body) &&
        record(body.detail) &&
        text(body.detail.code) &&
        /^[a-z_]{1,80}$/.test(body.detail.code)
          ? body.detail.code
          : fallback;
      throw new ApiError(code, retryDelay(response));
    }
    const job = parseJob(body);
    return {
      ...job,
      retryAfter:
        job.status === "completed" || job.status === "failed"
          ? retryDelay(response)
          : 0,
    };
  } catch (error) {
    if (signal.aborted) throw signal.reason;
    if (error instanceof ApiError) throw error;
    throw new ApiError("network");
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", abort);
  }
}

function pause(signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(signal.reason);
      return;
    }
    const abort = () => {
      clearTimeout(timer);
      signal.removeEventListener("abort", abort);
      reject(signal.reason);
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", abort);
      resolve();
    }, 1500);
    signal.addEventListener("abort", abort, { once: true });
  });
}

export async function runAudit(
  url: string,
  locale: Locale,
  update: (job: AuditJob) => void,
  signal: AbortSignal,
): Promise<AuditJob> {
  const started = Date.now();
  let job = await request(
    "/audits",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, locale }),
    },
    signal,
    70_000,
  );
  update(job);
  for (let polls = 0; polls < 40; polls++) {
    if (job.status === "completed") return job;
    if (job.status === "failed")
      throw new ApiError(
        job.error?.code || "internal_error",
        job.retryAfter || 0,
      );
    await pause(signal);
    const remaining = 120_000 - (Date.now() - started);
    if (remaining <= 0) throw new ApiError("poll_timeout");
    job = await request(`/audits/${job.id}`, {}, signal, remaining);
    update(job);
  }
  throw new ApiError("poll_timeout");
}
