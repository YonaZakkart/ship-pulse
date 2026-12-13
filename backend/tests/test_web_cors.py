"""Browser access is restricted to configured origins without changing admission."""

import asyncio

import httpx
import pytest
from pydantic import ValidationError
from test_agent_api import SEED

from shippulse.api import create_app
from shippulse.settings import Settings

ORIGIN = "https://shippulse-test.vercel.app"


def test_public_frontend_preflight_and_error_headers() -> None:
    async def scenario():
        settings = Settings(agent_seed_phrase=SEED, ms_ingest_key=None, web_origins=[ORIGIN])
        app = create_app(settings)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://test"
        ) as client:
            allowed = await client.options(
                "/audits",
                headers={
                    "Origin": ORIGIN,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type",
                },
            )
            assert allowed.status_code == 200
            assert allowed.headers["access-control-allow-origin"] == ORIGIN
            assert "access-control-allow-credentials" not in allowed.headers
            unknown = await client.options(
                "/audits",
                headers={
                    "Origin": "https://unknown.example",
                    "Access-Control-Request-Method": "POST",
                },
            )
            assert unknown.status_code == 400
            assert "access-control-allow-origin" not in unknown.headers
            error = await client.get("/audits/expired", headers={"Origin": ORIGIN})
            assert error.status_code == 404
            assert error.headers["access-control-allow-origin"] == ORIGIN
            assert "Retry-After" in error.headers["access-control-expose-headers"]
            assert "Location" in error.headers["access-control-expose-headers"]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://*.vercel.app",
        "https://site.example/",
        "https://user@site.example",
        "http://site.example",
    ],
)
def test_configuration_rejects_non_origin_or_wildcard(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(agent_seed_phrase=SEED, web_origins=[origin])
