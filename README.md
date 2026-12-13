# ShipPulse

ShipPulse runs small reliability checks for newly deployed web apps. Submit a public HTTPS URL to get measured evidence and actionable configuration snippets in the web dashboard or through the ASI:One agent.

**Status:** conversational audits, plain-language reviews, live progress and bounded reports are deployed. Render reports `shippulse-3`; the public dashboard and three owned HTTPS targets passed deployment checks on December 13, 2026. Acceptance through the ASI:One conversation UI remains pending. No paid AI calls are made. See the [validation record and remaining acceptance steps](docs/validation.md).

**[Open the live demo](https://ship-pulse-test.vercel.app/)** · [Illustrative example](https://ship-pulse-test.vercel.app/sample/index.html) · [Original static Space](https://huggingface.co/spaces/YonaZakkart/ship-pulse)

The dashboard contacts the submitted public HTTPS target under the server's resource limits. The separately linked example report uses illustrative numbers and configuration snippets and contacts no target websites. Its before/after toggle is a preview of a later comparison experience, not a measured improvement or persistent audit history.

## Try it

1. Open the live demo; no login is required for the web dashboard.
2. Enter your public HTTPS app URL and run a check. Watch the elapsed timer and sample count; the free backend can take longer to wake up.
3. Review the measurements and three suggested next steps. Switch to **Plain language** to read the explanations, actions and verification steps.
4. Reopen the recent report during the five-minute domain cooldown, or explore the illustrative example without contacting any target.

For the conversational entry point, use the public [ShipPulse Agentverse profile](https://agentverse.ai/agents/details/agent1qf0uyp2jv9m9hgnn3wndep7xzvj4j5j2ztkehtpn7hpg5385jcnps74hqxw/profile). Agentverse conversations have been confirmed by the builder; final ASI:One UI acceptance is tracked separately.

<details>
<summary>See a real deployed report in Spanish</summary>

![A real ShipPulse report showing ten samples, response timings, HTTPS verification and three recommendations in Spanish](docs/images/live-report-es.png)

Captured from the public dashboard on December 13, 2026 while checking its own Vercel deployment. This is one small observation; its timings and score can change. The screenshot is separate from the illustrative example.

</details>

## MVP scope

- Bounded latency sampling with p50, p95, maximum latency, error rates, and HTTP status distribution.
- TLS certificate and response header inspection.
- A deterministic health score and three evidence-based recommendations with copyable fixes.
- A web dashboard in English and Spanish, plus an Agentverse agent accessible through ASI:One.
- SSRF protection, validated connections, redirect checks, strict resource limits, and domain cooldowns.

## Delivery blocks

1. Validate the ASI:One agent integration and Docker deployment with a fixed reply.
2. Build the audit API with SSRF protection and resource limits.
3. Add network measurements, deterministic scoring, and bilingual recommendations without paid AI.
4. Ship the bilingual web dashboard.
5. Connect the conversational agent to the shared audit service.
6. Validate the deployed flow and prepare the demo.

The backend uses Python, FastAPI, httpx, and the official `uagents-core` ACP adapter in one process on Render Free. The dashboard runs on Vercel Hobby; the original illustrative preview remains in a free static Space. Audit jobs use temporary in-memory storage and polling.

```mermaid
flowchart LR
    Web[Web dashboard] --> API[FastAPI]
    Chat[ASI:One / Agentverse] --> ACP[Signed ACP adapter]
    API --> Service[Shared audit service]
    ACP --> Service
    Service --> Guard[Public HTTPS guard and pinned connections]
    Guard --> Measurements[Bounded samples, TLS and headers]
    Measurements --> Report[Deterministic score and EN/ES advice]
    Report --> Memory[Temporary in-memory reports]
    Memory --> API
    Memory --> ACP
```

Persistent history, before-and-after comparisons, heavy load testing, queues, server-sent events, and a second AI provider are planned for later iterations.

## Development

The MVP is developed directly on `main`, with one verified commit per delivery block. Commits use English and contain no co-author trailers. Backend endpoints include `/health`, `/status`, `/chat` (`/submit` is an alias), `POST /audits`, and `GET /audits/{id}`. `/health` reports the public agent address, inspection-worker availability, and `ai_enabled: false`. No LLM calls are implemented.

## Run the static demo locally

```bash
python3 -m http.server 8080 --directory spaces/demo
```

Open `http://localhost:8080`. No dependencies or API keys are required for the demo. The live-audit dashboard source lives separately in `web/`; its example report is a frozen copy of this preview.

## Republish the demo

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-deploy.txt
.venv/bin/hf auth login
.venv/bin/python scripts/deploy_demo.py --repo-id YOUR_ACCOUNT/ship-pulse
```

The deployment script creates a public static Space and uploads only the four files in `spaces/demo/`. It refuses to change the SDK of an existing non-static Space. It never uploads the repository root or reads application API keys. Review the live page after publication; a running Space alone does not verify the UI.

## Run the dashboard locally

The frontend uses React, strict TypeScript, Vite, and i18next. Use Node.js 22.12 or newer within the 22.x line and the pnpm version pinned in `web/package.json`.

```bash
pnpm --dir web install --frozen-lockfile
pnpm --dir web dev
pnpm --dir web check
pnpm --dir web test
pnpm --dir web build
```

Configure `WEB_ORIGINS=["http://127.0.0.1:5173"]` on a local backend and point the frontend's `VITE_API_BASE_URL` to it for local browser integration. Never copy the root `.env` into `web/`. Only the language preference is persisted in the browser; URLs and reports are not saved. Requests use no browser credentials, submission is never automatically retried, and polling has a fixed upper bound. A linked example report is clearly marked as illustrative.

After a successful check, **View recent report** reopens the last report for the same normalized input URL (including its query) and report language during the remaining domain cooldown. The label makes clear that no new check runs, and the countdown shows when a fresh check becomes available. This keeps only one report and URL key in page memory; a reload clears them. No additional HTTP request, target traffic or quota consumption occurs when reopening. Changing the URL/query/language does not reuse an unrelated report. Actual network checks retain the shared five-minute domain cooldown. Failed jobs now expose the remaining wait immediately, rather than requiring another submission to discover it.

Completed reviews include **Technical / Plain language** reading controls. Plain language explains what was checked, what the observations mean, what to do, and how to verify a change. It keeps the same score and measurements, with technical snippets available on demand. Switching modes does not start another audit. Reports from older backends remain readable in technical mode; the plain-language control becomes available when the report includes the new explanations. Report text retains the language requested when the audit was created.

While a check is running, an elapsed timer starts at submission and the stage list separates connecting to the service, queueing, target validation, HTTPS inspection, sample collection, and report preparation. Before a job is accepted, the UI says **Connecting to the audit service**. After eight seconds it explains that the free service may be waking up; it does not claim that the target is already being validated or that a cold start is confirmed.

The existing bounded polling reads actual server progress: finished samples, sample target, HTTP requests used, and the request limit. The sample bar advances only when response checks finish, including failed attempts. Redirects use requests without adding samples; partial checks keep their actual count. Preparation is indeterminate and there is no estimated completion percentage or remaining-time promise. Fast stages can finish between polls. Older backends still show the timer and stage list without invented sample counts. **Stop waiting** stops local polling; the server may still complete its bounded job. The timer is separate from target latency, and screen readers announce status changes without reading every clock tick.

## Deploy the dashboard to Vercel

Import this repository on the free Hobby plan. Use branch `main`, **Root Directory `web`**, framework **Vite**, Node.js **22.x**, build command `pnpm build`, and output directory `dist`. Keep dashboard command overrides disabled: `web/vercel.json` sets `pnpm install --frozen-lockfile` for installation. No backend functions or paid integrations are required.

Add these environment variables before deployment (Production and Preview):

```dotenv
VITE_API_BASE_URL=https://ship-pulse-api.onrender.com
ENABLE_EXPERIMENTAL_COREPACK=1
```

The root and frontend `package.json` files both pin pnpm 10.34.10 so Vercel can discover the manager from either directory. The lockfile uses a single YAML document compatible with pnpm 10. The second setting makes Vercel use this pinned version through [Corepack](https://vercel.com/docs/builds/configure-a-build). You may import **only `web/.env.example`**, which contains these public settings. Do not import the repository's root `.env`: agent identity, Agentverse credentials, AI keys, and Merry Shipmas secrets belong only in the backend. Every `VITE_*` value is public in the browser bundle. Environment changes require a new frontend build.

After Vercel assigns the production URL, set **`WEB_ORIGINS` in Render**, using the exact origin without a trailing slash:

```json
["https://YOUR-ACTUAL-PROJECT.vercel.app"]
```

Then use **Manual Deploy → Deploy latest commit** for `ship-pulse-api`. Its `/health` must report `stage: chat-audits`. Without a configured allowed origin, the API denies browser cross-origin access. CORS permits only GET/POST and Content-Type, exposes Location/Retry-After, and does not enable credentials. Preview domains require separate explicit allowlisting if needed; do not use a wildcard.

The production domain under Vercel's Domains section is the public demo URL. Verify it in a private browser window without a Vercel login, then submit one owned public HTTPS URL. A successful build alone does not verify the deployed API connection. The free Render service may sleep, and in-memory jobs disappear on restart.

## Run the backend

Python 3.13 and [uv](https://docs.astral.sh/uv/getting-started/installation/) are required:

```bash
uv sync --project backend
uv run --project backend python -m shippulse.identity --create-seed
uv run --project backend uvicorn shippulse.api:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

The identity command creates `AGENT_SEED_PHRASE` in your ignored `.env` only when no identity exists, and prints only its public address. Preserve this secret across restarts and deployments. An existing empty seed entry must be filled privately before running the service.

```bash
uv run --project backend ruff check backend/src backend/tests
uv run --project backend ruff format --check backend/src backend/tests
uv run --project backend mypy --config-file backend/pyproject.toml backend/src
uv run --project backend pytest backend/tests -q
```

The agent accepts signed ACP envelopes, verifies signatures and destination, and acknowledges messages through the sender's callback registered in Almanac. Send one public HTTPS URL per message, for example `es: Audita https://YOUR-PUBLIC-APP.example/`. Prefix with `es:` or `en:` to select the language explicitly; a short-lived language preference is kept per verified sender/session. Missing, multiple, or invalid URLs receive an actionable prompt.

A valid URL receives a nonterminal progress message followed by a terminal report in the same signed ACP session. The webhook returns after the initial delivery; the audit continues in a bounded, supervised task. It submits to the **same in-process service as the web**, sharing DNS/IP validation, request budgets, queue capacity, domain cooldowns, and global limits. Sender limits use the verified ACP identity across sessions. The report includes its audit ID (also readable through `GET /audits/{id}`), score/grade, sample count, p50/p95/max, errors/statuses, TLS evidence, and exactly three scoped snippets. Unknown measurements remain explicit and partial scores are provisional. Remote response bodies and arbitrary headers never become chat instructions or snippets.

Duplicate envelopes do not enqueue more work, including when the final callback fails. Final delivery failures produce metadata-only `agent_audit` logs without conversation contents, identities, target URLs, or upstream error text. Reports have one final delivery attempt; a failed callback is not automatically retried. Restarting the free instance loses pending conversations and in-memory reports.

Registered callbacks may use other public domains. Each must use HTTPS on port 443 without URL credentials, an IP literal, or a fragment. DNS resolution is bounded to two seconds and every returned address must be public. The connection uses a validated IP with the original Host and TLS server name; certificate verification stays enabled. A separate connection pool per delivery prevents TLS connections from being reused across different callback domains. Redirects and environment proxies are disabled. Each delivery has a 15-second deadline covering registry lookup, DNS and callback requests. An unsafe or missing initial callback fails closed before any audit is submitted.

Messages are capped at 64 KiB, text at 4,000 characters, and in-flight conversations at four, including their audit continuations. Each audit has a 25-second budget including queue time; callback delivery and free-host wake-up time are separate. Per-sender and global chat limits allow 10 and 60 new messages per minute in addition to the shared audit limits. Duplicate tracking lasts five minutes; all admission state is temporary and resets with the process. ACK messages do not trigger reply loops. Language preferences last 15 minutes with at most 1,024 stored sender/session pairs.

## Deploy the backend on Render Free

1. In Render, select **New → Blueprint** and connect this repository on `main`. The root `render.yaml` defines one Docker web service named `ship-pulse-api` with **plan: free**. Keep the repository root as the build context.
2. Review the resource list: one Free web service, no database, disk, worker, or paid resources. Copy `AGENT_SEED_PHRASE` from your local `.env` to the requested secret field. Neither `AGENTVERSE_API_KEY` nor `ASI_ONE_API_KEY` is needed by the running service.
3. Deploy the Blueprint. Automatic deployments are disabled to preserve shared build minutes; later code changes require **Manual Deploy → Deploy latest commit**.
4. Open `https://YOUR-SERVICE.onrender.com/health`. Expect `status: ok`, your public `agent_address`, `stage: chat-audits`, `scoring_version: shippulse-3`, `progress_enabled: true`, `audits_enabled: true`, and `ai_enabled: false`. The scoring version identifies the bounded-body report update; verify an actual ASI:One conversation separately.
5. Use `https://YOUR-SERVICE.onrender.com/chat` for the subsequent Agentverse FastAPI registration step. Complete external verification before claiming ASI:One support is live.

Render's free instance hours, bandwidth, and build minutes are shared across a workspace, including existing projects. Free compute alone does not prevent bandwidth/build overages when a payment method is attached. Verify Billing and available quotas before deployment; if the workspace can incur charges, use a separate free workspace without a payment method instead. Do not modify or pause existing projects for this service. See [Render's free service limits](https://render.com/docs/free).

Free services sleep when idle and lose in-memory state on restart. Wake-up time is separate from target-site latency. No artificial keep-alive pings are used. The Docker image runs as a non-root user and includes only production backend sources, manifests, and locked dependencies; `.env` and private documentation are excluded by an allowlist in `.dockerignore`.

## Live backend and agent registration

- Health: [ship-pulse-api.onrender.com/health](https://ship-pulse-api.onrender.com/health)
- Agent webhook: `https://ship-pulse-api.onrender.com/chat`
- Public agent address: `agent1qf0uyp2jv9m9hgnn3wndep7xzvj4j5j2ztkehtpn7hpg5385jcnps74hqxw`

Registration and active status are verified. The user confirmed a real URL diagnosis through **ShipPulse → Chat with Agent** after deploying the conversational auditor. The public listing now describes audit capabilities and uses audit starter prompts. Health confirms process availability and identity. Send `es: Audita https://ship-pulse-test.vercel.app/` for an acknowledgement/progress message followed by the measured report. Wait at least five minutes before testing the same domain in English (`en: Audit ...`), because web and chat share the domain cooldown. Real EN/ES delivery from the ASI:One conversation UI remains an acceptance check.

To register or update the same identity explicitly from a local checkout:

```bash
uv run --project backend python -m shippulse.register --endpoint https://ship-pulse-api.onrender.com/chat
```

Run this after deployment to replace the old connection-preview listing and starter prompts. This CLI first checks that remote health and the local seed produce the same public address and that the conversational audit worker is deployed. It then uses the local `AGENTVERSE_API_KEY` for registration and activation. It does not run at server startup, consume LLM tokens, or register a new identity on each deployment.

## Optional Merry Shipmas user counting

Configure `MS_INGEST_KEY` privately in Render's **Environment** settings, using the value provided for project `shippulse-ac1683`. The local `.env` is never included in the Docker image. Then manually deploy the latest commit because automatic deployments are disabled.

A newly handled, verified chat queues the supplied HMAC-based user-count event on channel `fetch`. The payload contains only `project_id`, `channel`, and `hashed_person_id`; it does not include sender addresses, chat content, or API credentials. The ingest key is sent only as the header on the fixed Merry Shipmas endpoint, with redirects disabled.

Counting runs separately from agent delivery with a bounded queue, in-process deduplication, and a three-second deadline. Health checks, ACKs, rejected messages, duplicate deliveries, and failed agent replies do not count. Tracking failures never change a successful agent reply. Pending events can be dropped on restart or queue overflow; this is a best-effort counter, not a durable event log. No synthetic test events are sent to the live counter.

`/health` exposes `shipmas_tracking_enabled` to indicate that a nonempty key is configured. This flag does not confirm that Merry Shipmas has accepted an event. Without a key, no tracking requests are made.

## Agentverse readiness checks

Agentverse probes the registered webhook with `HEAD` and an `x-uagents-address` header. `/health` alone does not prove protocol reachability. Both `/chat` and `/submit` support this probe:

```bash
curl --head -H 'x-uagents-address: agent1qf0uyp2jv9m9hgnn3wndep7xzvj4j5j2ztkehtpn7hpg5385jcnps74hqxw' https://ship-pulse-api.onrender.com/chat
```

For the configured address while the application is running, expect HTTP 200, `x-uagents-status: ready`, and `x-uagents-response-time-hint: 15`. An unknown address returns `not-ready`; an omitted address returns `indeterminate`. Probes have no response body, do not deliver messages, and do not count as Merry Shipmas users. They report `not-ready` before startup and after shutdown.

If Agentverse reports the agent as unreachable, check this probe as well as `/health` and the registered endpoint. After deploying a readiness fix, refresh the Agentverse profile before retrying a chat. A passing probe establishes readiness; successful message delivery must still be verified separately.

Protocol reference: [official uAgents ASGI readiness handler](https://github.com/fetchai/uAgents/blob/main/python/src/uagents/asgi.py).

## Diagnosing chat delivery

The Docker command disables general access logs. An empty Render log therefore does not establish that a request never arrived. The application emits a separate `shippulse.chat` line for each `HEAD` or `POST` on `/chat` and `/submit`; `/health` remains quiet.

Each line reports the HTTP status, connection mode (`sync` or `async`), validation/delivery stage, sender kind, signature presence, and duration. Delivery failures also report a fixed reason, the phase (`registry`, `callback_resolution`, `ack`, or `reply`), and the upstream HTTP status when available. No message text, sender address, signature value, query string, credentials, callback URL, or upstream error body is logged.

For example, `http_status=502 mode=async stage=delivery ... delivery_phase=ack upstream_status=406 reason=upstream_http_error` identifies a gateway rejection while sending the acknowledgement. It does not establish the gateway's reason for rejecting it. `http_status=401 ... stage=signature` identifies an incoming signature failure. Readiness success and successful chat delivery remain separate checks.

After manually deploying this instrumentation, send one connection message from the normal chat and inspect the new `shippulse.chat` line in Render. This instrumentation provides evidence; it does not itself fix a failed conversation or enable audits.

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

Deploy the frontend before manually updating Render: it accepts older reports and the new optional body-limit metadata. After the frontend is ready, use **Manual Deploy → Deploy latest commit** in Render and confirm `/health` reports `scoring_version: shippulse-3` and `progress_enabled: true`. No new environment variables or paid services are required.

Missing TLS metadata or partial coverage makes the score provisional and prevents a positive readiness grade. Unknown values stay null. Percentiles use only observed HTTP response timings, including HTTP errors; transport failures contribute to error rate without invented timings. Error rate is null when there are no samples. The score is a heuristic for this small observation, not a security certification or a capacity estimate. Reports describe the last completed response's headers and TLS metadata.
