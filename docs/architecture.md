# Architecture and MVP scope

[Home](../README.md) · [Documentation](README.md)

A React dashboard and a signed ACP agent adapter both submit to one audit service. Measurements, deterministic scoring and bilingual explanations are shared; no LLM or paid model provider is called.

## MVP scope

- Bounded latency sampling with p50, p95, maximum latency, error rates, and HTTP status distribution.
- TLS certificate and response header inspection.
- A deterministic health score and three evidence-based recommendations with copyable fixes.
- A web dashboard in English and Spanish, plus an Agentverse agent accessible through ASI:One.
- SSRF protection, validated connections, redirect checks, strict resource limits, and domain cooldowns.

## Shared service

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

## Code map

| Path | Responsibility |
| --- | --- |
| `web/src/` | Form, progress polling, bilingual reports and plain-language controls |
| `backend/src/shippulse/api.py` | HTTP and signed ACP entry points |
| `backend/src/shippulse/audits.py` | In-memory jobs, shared admission and resource policy |
| `backend/src/shippulse/measurement.py` | Bounded sampling and evidence collection |
| `backend/src/shippulse/reports.py` | Deterministic score, grades and recommendations |
| `backend/src/shippulse/chat.py` | Supervised conversational audits and final delivery |
| `spaces/demo/` | Illustrative example, separate from measured reports |

For deployed evidence and unfinished acceptance, see [validation](validation.md).
