# Conversational agent

[Home](../README.md) · [Documentation](README.md)

The public [ShipPulse profile](https://agentverse.ai/agents/details/agent1qf0uyp2jv9m9hgnn3wndep7xzvj4j5j2ztkehtpn7hpg5385jcnps74hqxw/profile) identifies the registered agent. Agentverse conversations have been confirmed by the builder; real ASI:One UI acceptance in both languages remains pending in the [validation record](validation.md). Commands below run from the repository root.

## Messages and reports

The agent accepts signed ACP envelopes, verifies signatures and destination, and acknowledges messages through the sender's callback registered in Almanac. Send one public HTTPS URL per message, for example `es: Audita https://YOUR-PUBLIC-APP.example/`. Prefix with `es:` or `en:` to select the language explicitly; a short-lived language preference is kept per verified sender/session. Missing, multiple, or invalid URLs receive an actionable prompt.

A valid URL receives a nonterminal progress message followed by a terminal report in the same signed ACP session. The webhook returns after the initial delivery; the audit continues in a bounded, supervised task. It submits to the **same in-process service as the web**, sharing DNS/IP validation, request budgets, queue capacity, domain cooldowns, and global limits. Sender limits use the verified ACP identity across sessions. The report includes its audit ID (also readable through `GET /audits/{id}`), score/grade, sample count, p50/p95/max, errors/statuses, TLS evidence, and exactly three scoped snippets. Unknown measurements remain explicit and partial scores are provisional. Remote response bodies and arbitrary headers never become chat instructions or snippets.

Duplicate envelopes do not enqueue more work, including when the final callback fails. Final delivery failures produce metadata-only `agent_audit` logs without conversation contents, identities, target URLs, or upstream error text. Reports have one final delivery attempt; a failed callback is not automatically retried. Restarting the free instance loses pending conversations and in-memory reports.

Registered callbacks may use other public domains. Each must use HTTPS on port 443 without URL credentials, an IP literal, or a fragment. DNS resolution is bounded to two seconds and every returned address must be public. The connection uses a validated IP with the original Host and TLS server name; certificate verification stays enabled. A separate connection pool per delivery prevents TLS connections from being reused across different callback domains. Redirects and environment proxies are disabled. Each delivery has a 15-second deadline covering registry lookup, DNS and callback requests. An unsafe or missing initial callback fails closed before any audit is submitted.

Messages are capped at 64 KiB, text at 4,000 characters, and in-flight conversations at four, including their audit continuations. Each audit has a 25-second budget including queue time; callback delivery and free-host wake-up time are separate. Per-sender and global chat limits allow 10 and 60 new messages per minute in addition to the shared audit limits. Duplicate tracking lasts five minutes; all admission state is temporary and resets with the process. ACK messages do not trigger reply loops. Language preferences last 15 minutes with at most 1,024 stored sender/session pairs.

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

## Optional Merry Shipmas user counting

Configure `MS_INGEST_KEY` privately in Render's **Environment** settings, using the value provided for project `shippulse-ac1683`. The local `.env` is never included in the Docker image. Then manually deploy the latest commit because automatic deployments are disabled.

A newly handled, verified chat queues the supplied HMAC-based user-count event on channel `fetch`. The payload contains only `project_id`, `channel`, and `hashed_person_id`; it does not include sender addresses, chat content, or API credentials. The ingest key is sent only as the header on the fixed Merry Shipmas endpoint, with redirects disabled.

Counting runs separately from agent delivery with a bounded queue, in-process deduplication, and a three-second deadline. Health checks, ACKs, rejected messages, duplicate deliveries, and failed agent replies do not count. Tracking failures never change a successful agent reply. Pending events can be dropped on restart or queue overflow; this is a best-effort counter, not a durable event log. No synthetic test events are sent to the live counter.

`/health` exposes `shipmas_tracking_enabled` to indicate that a nonempty key is configured. This flag does not confirm that Merry Shipmas has accepted an event. Without a key, no tracking requests are made.
