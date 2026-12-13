import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, runAudit, validPublicUrl } from "./api";

const id = "f7673faa-adac-4b7a-8f98-87450d62818e";
const job = {
  id,
  url: "https://example.com/",
  locale: "en",
  status: "queued",
  stage: "validating",
  result: null,
  error: null,
};
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("audit API workflow", () => {
  it("carries the remaining domain wait from a failed job", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            ...job,
            status: "failed",
            error: { code: "http_error" },
          }),
          { headers: { "Retry-After": "180" } },
        ),
      ),
    );
    await expect(
      runAudit(
        "https://example.com/",
        "en",
        () => {},
        new AbortController().signal,
      ),
    ).rejects.toMatchObject({ code: "http_error", retryAfter: 180 });
  });
  it("preserves live sample counts and rejects impossible progress", async () => {
    const progress = {
      samples_completed: 3,
      samples_target: 10,
      requests_used: 4,
      request_limit: 20,
    };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            ...job,
            status: "failed",
            error: { code: "deadline_exceeded" },
            progress,
          }),
        ),
      ),
    );
    const updates: unknown[] = [];
    await expect(
      runAudit(
        "https://example.com/",
        "en",
        (next) => updates.push(next.progress),
        new AbortController().signal,
      ),
    ).rejects.toMatchObject({ code: "deadline_exceeded" });
    expect(updates).toEqual([progress]);
    for (const bad of [
      { ...progress, samples_completed: 11 },
      { ...progress, samples_completed: -1 },
      { ...progress, samples_completed: 1.5 },
      { ...progress, samples_target: 0 },
      { ...progress, request_limit: 21 },
      { ...progress, requests_used: 21 },
      { ...progress, requests_used: 2 },
    ]) {
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(
          new Response(
            JSON.stringify({
              ...job,
              status: "failed",
              error: { code: "deadline_exceeded" },
              progress: bad,
            }),
          ),
        ),
      );
      await expect(
        runAudit(
          "https://example.com/",
          "en",
          () => {},
          new AbortController().signal,
        ),
      ).rejects.toMatchObject({ code: "invalid_response" });
    }
  });

  it("accepts a measured report and preserves unknown metadata and partial coverage", async () => {
    const result = {
      kind: "audit",
      final_url: "https://example.com/",
      requests_used: 2,
      final_headers: { "cache-control": "no-store" },
      tls: { verified: null, expires_at: null, days_remaining: null },
      measurements: {
        requested_samples: 10,
        samples_collected: 2,
        body_limited_samples: 1,
        p50_ms: 32,
        p95_ms: 41,
        max_ms: 41,
        error_rate: 0,
        partial: true,
        stop_reason: "deadline",
        status_counts: { "200": 2 },
      },
      diagnosis: {
        score: 82,
        grade: null,
        provisional: true,
        mode: "deterministic",
        scoring_version: "shippulse-1",
        summary: {
          checked: "Two checks completed.",
          assessment: "No failures in the observed checks.",
          caveat: "Partial sample.",
        },
        findings: [1, 2, 3].map((n) => ({
          code: `fixture-${n}`,
          kind: "maintenance",
          title: "Fixture",
          explanation: "Fixture evidence",
          priority: "medium",
          simple: {
            title: "Plain title",
            meaning: "Observed evidence",
            action: "Review settings",
            check: "Repeat later",
          },
          evidence: [{ metric: "samples", value: 2 }],
          snippet: {
            language: "http",
            code: "Cache-Control: no-store",
            scope: "Fixture",
          },
        })),
      },
    };
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response(JSON.stringify({ ...job, status: "completed", result })),
        ),
    );
    const completed = await runAudit(
      "https://example.com/",
      "en",
      () => {},
      new AbortController().signal,
    );
    expect(completed.result?.diagnosis?.grade).toBeNull();
    expect(completed.result?.measurements?.partial).toBe(true);
    expect(completed.result?.diagnosis?.findings).toHaveLength(3);
    expect(completed.result?.measurements?.body_limited_samples).toBe(1);
    for (const invalid of [-1, 3, 0.5]) {
      const malformed = {
        ...result,
        measurements: { ...result.measurements, body_limited_samples: invalid },
      };
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(
          new Response(
            JSON.stringify({
              ...job,
              status: "completed",
              result: malformed,
            }),
          ),
        ),
      );
      await expect(
        runAudit(
          "https://example.com/",
          "en",
          () => {},
          new AbortController().signal,
        ),
      ).rejects.toMatchObject({ code: "invalid_response" });
    }
    for (const invalid of [
      { priority: "urgent" },
      { simple: { title: "Missing action and verification" } },
    ]) {
      const malformed = structuredClone(result);
      const first = malformed.diagnosis.findings[0];
      if (!first) throw new Error("Fixture must contain findings");
      Object.assign(first, invalid);
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(
          new Response(
            JSON.stringify({
              ...job,
              status: "completed",
              result: malformed,
            }),
          ),
        ),
      );
      await expect(
        runAudit(
          "https://example.com/",
          "en",
          () => {},
          new AbortController().signal,
        ),
      ).rejects.toMatchObject({ code: "invalid_response" });
    }
  });

  it("stops polling after the bounded number of reads", async () => {
    vi.useFakeTimers();
    const fetcher = vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(new Response(JSON.stringify(job))),
      );
    vi.stubGlobal("fetch", fetcher);
    const work = runAudit(
      "https://example.com/",
      "en",
      () => {},
      new AbortController().signal,
    );
    const rejected = expect(work).rejects.toMatchObject({
      code: "poll_timeout",
    });
    await vi.advanceTimersByTimeAsync(62_000);
    await rejected;
    expect(fetcher).toHaveBeenCalledTimes(41);
    expect(
      fetcher.mock.calls.filter(
        (call) => (call[1] as RequestInit).method === "POST",
      ),
    ).toHaveLength(1);
  });

  it("rejects misleading URL syntax before submission", () => {
    for (const value of [
      "http://example.com",
      "https://127.1",
      "https://user@example.com",
      "https://example.com/#key",
      "https://example.com:8443",
      "https://example.com/\\npath",
    ]) {
      expect(validPublicUrl(value)).toBe(false);
    }
    expect(validPublicUrl("https://example.com/health")).toBe(true);
  });
  it("submits once, polls only the returned ID, and stops at a terminal job", async () => {
    vi.useFakeTimers();
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(job), { status: 202 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            ...job,
            status: "failed",
            error: { code: "http_error", message: "fixture" },
          }),
        ),
      );
    vi.stubGlobal("fetch", fetcher);
    const updates: string[] = [];
    const work = runAudit(
      "https://example.com/",
      "en",
      (next) => updates.push(next.status),
      new AbortController().signal,
    );
    const rejected = expect(work).rejects.toMatchObject({ code: "http_error" });
    await vi.advanceTimersByTimeAsync(1500);
    await rejected;
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(String(fetcher.mock.calls[1]?.[0])).toMatch(
      new RegExp(`/audits/${id}$`),
    );
    expect(updates).toEqual(["queued", "failed"]);
  });

  it("does not retry POST on rate limits and exposes Retry-After", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: { code: "domain_cooldown" } }), {
        status: 429,
        headers: { "Retry-After": "300" },
      }),
    );
    vi.stubGlobal("fetch", fetcher);
    await expect(
      runAudit(
        "https://example.com/",
        "es",
        () => {},
        new AbortController().signal,
      ),
    ).rejects.toMatchObject({ code: "domain_cooldown", retryAfter: 300 });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("stops immediately when a report expires", async () => {
    vi.useFakeTimers();
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(job), { status: 202 }))
      .mockResolvedValueOnce(new Response("{}", { status: 404 }));
    vi.stubGlobal("fetch", fetcher);
    const work = runAudit(
      "https://example.com/",
      "en",
      () => {},
      new AbortController().signal,
    );
    const rejected = expect(work).rejects.toBeInstanceOf(ApiError);
    await vi.advanceTimersByTimeAsync(1500);
    await rejected;
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("rejects malformed jobs before following any job URL", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ...job, id: "https://evil.example/" }), {
        status: 202,
      }),
    );
    vi.stubGlobal("fetch", fetcher);
    await expect(
      runAudit(
        "https://example.com/",
        "en",
        () => {},
        new AbortController().signal,
      ),
    ).rejects.toMatchObject({ code: "invalid_response" });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("aborts polling without issuing another HTTP request", async () => {
    vi.useFakeTimers();
    const fetcher = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify(job), { status: 202 }));
    vi.stubGlobal("fetch", fetcher);
    const controller = new AbortController();
    const work = runAudit(
      "https://example.com/",
      "en",
      () => {},
      controller.signal,
    );
    const rejection = expect(work).rejects.toBeDefined();
    await vi.advanceTimersByTimeAsync(0);
    controller.abort();
    await rejection;
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
});
