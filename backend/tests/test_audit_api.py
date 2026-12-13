"""The public inspection API uses the bounded worker and fails closed."""

import asyncio
from contextlib import asynccontextmanager

import httpx
import pytest
from pydantic import SecretStr
from test_agent_api import SEED, no_network, public_dns

from shippulse.api import create_app
from shippulse.audits import AuditPolicy
from shippulse.settings import Settings


@asynccontextmanager
async def api(handler, *, policy=None, resolver=public_dns):
    app = create_app(
        settings=Settings(agent_seed_phrase=SecretStr(SEED), ms_ingest_key=None),
        transport=httpx.MockTransport(no_network),
        audit_transport=httpx.MockTransport(handler),
        audit_resolver=resolver,
        audit_policy=policy or AuditPolicy(target_samples=1),
    )
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://test"
        ) as client:
            yield app, client


def test_create_poll_success_and_no_private_query_or_body() -> None:
    def respond(request):
        assert request.url.host == "93.184.216.34"
        return httpx.Response(
            200,
            headers={"x-content-type-options": "nosniff", "set-cookie": "fixture-cookie-secret"},
            stream=httpx.ByteStream(b"secret-body"),
        )

    async def scenario():
        async with api(respond) as (app, client):
            response = await client.post(
                "/audits",
                json={"url": "https://example.com/?token=fixture-query-secret", "locale": "es"},
            )
            assert response.status_code == 202, response.text
            job = response.json()
            assert job["status"] == "queued" and job["url"] == "https://example.com/"
            assert response.headers["location"] == "/audits/" + job["id"]
            await app.state.audits.wait_idle()
            polled = await client.get(response.headers["location"])
            assert polled.json()["status"] == "completed"
            assert polled.json()["result"]["kind"] == "audit"
            assert polled.json()["result"]["diagnosis"]["mode"] == "deterministic"
            for private in [
                "fixture-query-secret",
                "secret-body",
                "fixture-cookie-secret",
                "set-cookie",
            ]:
                assert private not in polled.text
            assert polled.headers["cache-control"] == "no-store"
            assert (await client.get("/audits/unknown")).status_code == 404
            spec = (await client.get("/openapi.json")).json()
            assert "requestBody" in spec["paths"]["/audits"]["post"]
            assert "429" in spec["paths"]["/audits"]["post"]["responses"]

    asyncio.run(scenario())


def test_slow_request_body_times_out_before_creating_a_job(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shippulse.api.AUDIT_INPUT_TIMEOUT", 0.01)

    async def chunks():
        yield b'{"url":"'
        await asyncio.Event().wait()

    async def scenario():
        async with api(no_network) as (_, client):
            response = await client.post(
                "/audits", content=chunks(), headers={"content-type": "application/json"}
            )
            assert response.status_code == 408

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "payload",
    [
        {"url": "http://example.com"},
        {"url": "https://127.0.0.1"},
        {"url": "https://user:pass@example.com"},
        {"url": "https://example.com:8080"},
        {"url": "https://example.com/" + "é" * 400},
        {"url": "https://example.com", "locale": "de"},
        {"url": "https://example.com", "concurrency": 100},
        {},
    ],
)
def test_invalid_requests_never_make_an_outbound_request(payload) -> None:
    async def scenario():
        async with api(no_network) as (_, client):
            response = await client.post("/audits", json=payload)
            assert response.status_code == 422

    asyncio.run(scenario())


def test_private_dns_is_terminal_failure_without_http_and_localized() -> None:
    async def scenario():
        async with api(no_network) as (app, client):
            response = await client.post(
                "/audits", json={"url": "https://internal.example", "locale": "es"}
            )
            assert response.status_code == 202
            await app.state.audits.wait_idle()
            failed = (await client.get(response.headers["location"])).json()
            assert failed["status"] == "failed"
            assert failed["error"]["code"] == "non_public_target"
            assert "públicas" in failed["error"]["message"]

    asyncio.run(scenario())


def test_forwarded_headers_cannot_bypass_client_limit_and_body_is_bounded() -> None:
    def respond(request):
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        async with api(respond) as (app, client):
            for index in range(3):
                response = await client.post(
                    "/audits",
                    json={"url": f"https://host{index}.example"},
                    headers={"x-forwarded-for": f"8.8.8.{index}"},
                )
                assert response.status_code == 202
                await app.state.audits.wait_idle()
            rejected = await client.post(
                "/audits",
                json={"url": "https://fourth.example"},
                headers={"x-forwarded-for": "1.1.1.1"},
            )
            assert rejected.status_code == 429 and int(rejected.headers["retry-after"]) > 0
            oversized = await client.post(
                "/audits", content=b"x" * 4097, headers={"content-type": "application/json"}
            )
            assert oversized.status_code == 413

    asyncio.run(scenario())


def test_expiry_cooldown_and_bad_json_have_stable_errors() -> None:
    def respond(request):
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        async with api(respond) as (app, client):
            created = await client.post("/audits", json={"url": "https://example.com/"})
            await app.state.audits.wait_idle()
            blocked = await client.post(
                "/audits", json={"url": "https://EXAMPLE.com/another", "locale": "es"}
            )
            assert blocked.status_code == 429
            assert blocked.json()["detail"]["code"] == "domain_cooldown"
            assert "Espera" in blocked.json()["detail"]["message"]
            clock = app.state.audits.clock
            app.state.audits.clock = lambda: clock() + 1000
            assert (await client.get(created.headers["location"])).status_code == 404
            for body in [b"not-json", b"[" * 1100 + b"]" * 1100]:
                invalid = await client.post(
                    "/audits", content=body, headers={"content-type": "application/json"}
                )
                assert invalid.status_code == 422
                assert invalid.json()["detail"]["code"] == "invalid_request"
                assert "not-json" not in invalid.text

    asyncio.run(scenario())
