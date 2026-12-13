# Audit API, limits and scoring

[Home](../README.md) · [Documentation](README.md)

Web and chat use the same audit service and safety limits. The API accepts public HTTPS targets only. Commands below run from the repository root.

## Bounded audit API

An audit requests ten sequential samples, sharing one budget of 20 HTTP requests including redirect hops. Reports contain nearest-rank p50/p95 and maximum latency, sample error rate, HTTP status distribution, selected headers, available TLS certificate metadata, and three recommendations in English or Spanish. Timings include DNS, redirects, fresh HTTPS connections, and bounded raw response transfer. This is a small observation, not a load test. A `completed` job can include HTTP errors or a partial sample; inspect the measurements and coverage fields.

```bash
curl -sS https://ship-pulse-api.onrender.com/audits \
  -H 'Content-Type: application/json' \
  --data '{"url":"https://YOUR-PUBLIC-APP.example/","locale":"en"}'
```

Replace the example domain with your public application. A successful submission returns HTTP 202, a queued job, and a `Location` header. Poll that location, for example `GET /audits/JOB_ID`, until `status` is `completed` or `failed`. OpenAPI is available at `/docs`. Set `locale` to `es` for Spanish inspection errors. Malformed inputs use stable error codes with an English fallback.

Limits are fixed by the server:

- 4 KiB input body with a five-second read timeout; only `url` and `locale` are accepted.
- Four queued/running jobs in total, processed by one background worker in the web process. Outbound inspection concurrency is one, below the maximum of three.
- Three accepted jobs per client and 20 globally per five minutes; a five-minute cooldown per normalized hostname, including redirect destinations. Agent callers share this admission service.
- At most 20 HTTP requests per job, including redirects, and a 25-second deadline including queue wait. Redirects and failed attempts consume the same request budget as samples.
- At most one MiB of consumed raw body data per response; bodies are streamed, discarded, and never decompressed or stored. A declared body above the cap is not consumed; an undeclared/streamed body is stopped at the cap. Both preserve observed status/TLS/headers instead of aborting the audit. `body_limited` identifies affected observations and `body_limited_samples` counts affected samples, including limited redirect bodies. Timings stop at the observed part and must not be interpreted as full-download or page-load time. A known exact-size body at the cap is accepted as complete; unknown completion at the cap is conservatively limited. Every stream is closed.
- Up to 128 reports, retained for 15 minutes after completion/failure. Restart, expiry, or a different instance can produce 404; there is no persistence or report history.

URL and DNS validation use the same public HTTPS guard as agent callbacks. Every redirect gets a new validation and a pinned connection with the original Host/SNI and certificate verification. Redirects to private, mixed, or disallowed destinations fail before connecting. Cookies, authorization, environment proxies, and automatic redirects are not forwarded. Only a bounded header allowlist is retained; query strings are removed from stored URL fields. Reports have unpredictable IDs but are not authenticated private reports.

Client limits use the socket peer and ignore `X-Forwarded-For`. Behind Render, multiple visitors can therefore share a conservative client bucket. Trusted proxy handling can be configured later using verified provider information; accepting a caller-supplied IP would let clients evade limits.

Structural URL errors return 422 without target traffic. DNS/security failures discovered by the worker return a terminal failed job. Admission failures return 429 with `Retry-After`; unknown or expired IDs return 404. Inspect the job's error code instead of polling indefinitely.

Terminal `GET /audits/{id}` responses also include `Retry-After` for the initial domain's actual remaining cooldown. Reading a report never extends that cooldown. The browser uses the header for recent-report availability and failed-job countdowns; it does not automatically retry. The initial POST still uses `Retry-After: 1` as a polling hint, not a freshness interval.

## Deterministic diagnosis

No LLM or paid AI service is called. Version `shippulse-3` starts at 100 and subtracts observed error-rate, latency, TLS, header, cache-policy, and coverage penalties. Findings are ordered by urgency and then penalty within a priority group. The report contains exactly three evidence-based fixes or maintenance suggestions, each with plain-language meaning, action and verification steps. Snippets are static examples with explicit scope; nothing is executed on the target. Any size-limited body makes the score provisional and prevents a positive readiness grade; the byte cap is not raised to obtain a report.

The `Review Recommended` grade covers configuration findings when a cache policy is already present, avoiding an unsupported `Needs Caching` diagnosis. No collected samples produces an inconclusive provisional grade rather than asserting a confirmed outage. Missing cache-policy advice starts with a private, revalidated page example; long-lived public caching is reserved for versioned public assets. CSP report-only mode is explicitly described as observation rather than enforcement. The conversation report also includes the shared plain-language summary.

The deployed backend reports `scoring_version: shippulse-3` and `progress_enabled: true`. When changing the report schema, deploy a backward-compatible frontend before manually updating Render. See the [deployment guide](deployment.md).

Missing TLS metadata or partial coverage makes the score provisional and prevents a positive readiness grade. Unknown values stay null. Percentiles use only observed HTTP response timings, including HTTP errors; transport failures contribute to error rate without invented timings. Error rate is null when there are no samples. The score is a heuristic for this small observation, not a security certification or a capacity estimate. Reports describe the last completed response's headers and TLS metadata.
