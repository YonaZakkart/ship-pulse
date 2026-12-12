# ShipPulse

ShipPulse is a conversational reliability agent for newly deployed web apps. Submit an HTTPS URL to get measured evidence and actionable configuration snippets through a web dashboard or ASI:One.

**Status:** a static, bilingual sample-report demo is published. The real audit backend and ASI:One agent are not implemented yet.

**[Open the demo](https://huggingface.co/spaces/YonaZakkart/ship-pulse)** · [Standalone page](https://yonazakkart-ship-pulse.static.hf.space)

The demo uses illustrative numbers and configuration snippets. Its before/after toggle is a preview of a later comparison experience, not a measured improvement or persistent audit history. It contacts no target websites and consumes no AI credits.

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

The planned backend uses Python, FastAPI, uAgents, and httpx. Backend hosting is pending: new Docker Spaces require a paid Hugging Face plan. The demo uses a free static Space. The web dashboard will deploy to Vercel. Initial audit jobs will use temporary in-memory storage and polling.

Persistent history, before-and-after comparisons, heavy load testing, queues, server-sent events, and a second AI provider are planned for later iterations.

## Development

The MVP is developed directly on `main`, with one verified commit per delivery block. Commits use English and contain no co-author trailers. Setup commands and deployment links will be added when the corresponding components exist.

## Run the static demo locally

```bash
python3 -m http.server 8080 --directory spaces/demo
```

Open `http://localhost:8080`. No dependencies or API keys are required for the demo. The initial MVP dashboard will be built separately from this static preview.

## Republish the demo

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-deploy.txt
.venv/bin/hf auth login
.venv/bin/python scripts/deploy_demo.py --repo-id YOUR_ACCOUNT/ship-pulse
```

The deployment script creates a public static Space and uploads only the four files in `spaces/demo/`. It refuses to change the SDK of an existing non-static Space. It never uploads the repository root or reads application API keys. Review the live page after publication; a running Space alone does not verify the UI.
