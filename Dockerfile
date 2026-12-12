FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_PROGRESS=1
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY backend/pyproject.toml backend/uv.lock ./
COPY backend/src ./src
RUN uv sync --frozen --no-dev --no-editable --no-cache
USER 10001:10001
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn shippulse.api:create_app --factory --host 0.0.0.0 --port \"${PORT:-10000}\" --workers 1 --no-proxy-headers --no-access-log"]
