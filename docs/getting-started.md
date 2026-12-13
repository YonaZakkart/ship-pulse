# Local development

[Home](../README.md) · [Documentation](README.md)

Run these commands from the repository root. Use a separate terminal for each server. The static example needs no credentials; real audits require the backend and its local agent identity.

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

## Run the static demo locally

```bash
python3 -m http.server 8080 --directory spaces/demo
```

Open `http://localhost:8080`. No dependencies or API keys are required for the demo. The live-audit dashboard source lives separately in `web/`; its example report is a frozen copy of this preview.
