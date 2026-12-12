# ShipPulse

ShipPulse is a conversational reliability agent for newly deployed web apps. Submit an HTTPS URL to get measured evidence and actionable configuration snippets through a web dashboard or ASI:One.

**Status:** project setup and MVP planning. The application and public deployments are not available yet.

## MVP scope

- Bounded latency sampling with p50, p95, maximum latency, error rates, and HTTP status distribution.
- TLS certificate and response header inspection.
- A deterministic health score and three evidence-based recommendations with copyable fixes.
- A web dashboard in English and Spanish, plus an Agentverse agent accessible through ASI:One.
- SSRF protection, validated connections, redirect checks, strict resource limits, and domain cooldowns.

## Delivery blocks

1. Validate the ASI:One agent integration and Docker deployment with a fixed reply.
2. Build the audit API with SSRF protection and resource limits.
3. Add network measurements, deterministic scoring, and structured AI explanations.
4. Ship the bilingual web dashboard.
5. Connect the conversational agent to the shared audit service.
6. Validate the deployed flow and prepare the demo.

The planned backend uses Python, FastAPI, uAgents, and httpx on Hugging Face Spaces. The web dashboard will deploy to Vercel. Initial audit jobs will use temporary in-memory storage and polling.

Persistent history, before-and-after comparisons, heavy load testing, queues, server-sent events, and a second AI provider are planned for later iterations.

## Development

The MVP is developed directly on `main`, with one verified commit per delivery block. Commits use English and contain no co-author trailers. Setup commands and deployment links will be added when the corresponding components exist.
