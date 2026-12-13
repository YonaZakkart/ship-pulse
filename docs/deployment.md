# Deployment

[Home](../README.md) · [Documentation](README.md)

The public dashboard runs on Vercel Hobby; the API and agent share one Render Free process. The original illustrative demo is a separate static Hugging Face Space. Commands below run from the repository root.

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

## Deploy the backend on Render Free

1. In Render, select **New → Blueprint** and connect this repository on `main`. The root `render.yaml` defines one Docker web service named `ship-pulse-api` with **plan: free**. Keep the repository root as the build context.
2. Review the resource list: one Free web service, no database, disk, worker, or paid resources. Copy `AGENT_SEED_PHRASE` from your local `.env` to the requested secret field. Neither `AGENTVERSE_API_KEY` nor `ASI_ONE_API_KEY` is needed by the running service.
3. Deploy the Blueprint. Automatic deployments are disabled to preserve shared build minutes; later code changes require **Manual Deploy → Deploy latest commit**.
4. Open `https://YOUR-SERVICE.onrender.com/health`. Expect `status: ok`, your public `agent_address`, `stage: chat-audits`, `scoring_version: shippulse-3`, `progress_enabled: true`, `audits_enabled: true`, and `ai_enabled: false`. The scoring version identifies the bounded-body report update; verify an actual ASI:One conversation separately.
5. Use `https://YOUR-SERVICE.onrender.com/chat` for the subsequent Agentverse FastAPI registration step. Complete external verification before claiming ASI:One support is live.

Render's free instance hours, bandwidth, and build minutes are shared across a workspace, including existing projects. Free compute alone does not prevent bandwidth/build overages when a payment method is attached. Verify Billing and available quotas before deployment; if the workspace can incur charges, use a separate free workspace without a payment method instead. Do not modify or pause existing projects for this service. See [Render's free service limits](https://render.com/docs/free).

Free services sleep when idle and lose in-memory state on restart. Wake-up time is separate from target-site latency. No artificial keep-alive pings are used. The Docker image runs as a non-root user and includes only production backend sources, manifests, and locked dependencies; `.env` and private documentation are excluded by an allowlist in `.dockerignore`.

## Republish the demo

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-deploy.txt
.venv/bin/hf auth login
.venv/bin/python scripts/deploy_demo.py --repo-id YOUR_ACCOUNT/ship-pulse
```

The deployment script creates a public static Space and uploads only the four files in `spaces/demo/`. It refuses to change the SDK of an existing non-static Space. It never uploads the repository root or reads application API keys. Review the live page after publication; a running Space alone does not verify the UI.

## Sharing metadata

The dashboard includes static OpenGraph and X card tags in `web/index.html`, with an opaque 1200 × 630 PNG at `web/public/opengraph.png`. Crawlers can read them without JavaScript. If the production domain changes, update the canonical URL, `og:url`, and absolute image URLs together. Rebuild and verify the HTML and image from the public deployment. Repository preview settings are managed separately in GitHub.
