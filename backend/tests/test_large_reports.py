"""Large bodies preserve useful evidence without lifting byte limits or cooldowns."""

import asyncio

import httpx
from test_agent_api import no_network
from test_audit_api import api

from shippulse.audits import AuditPolicy


def test_large_page_returns_a_provisional_diagnosis_and_keeps_cooldown():
    closed = []
    calls = []

    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            raise AssertionError("Known large bodies must never be consumed")
            yield b""  # pragma: no cover

        async def aclose(self):
            closed.append(True)

    def target(request):
        calls.append(request)
        return httpx.Response(
            200,
            headers={
                "content-length": "9999999",
                "content-type": "text/html",
                "cache-control": "no-store",
                "x-content-type-options": "nosniff",
            },
            stream=Body(),
        )

    async def scenario():
        async with api(target, policy=AuditPolicy(target_samples=3)) as (app, client):
            response = await client.post(
                "/audits", json={"url": "https://owned.example/", "locale": "es"}
            )
            await app.state.audits.wait_idle()
            polled = await client.get(response.headers["location"])
            job = polled.json()
            assert job["status"] == "completed"
            result = job["result"]
            assert result["measurements"]["body_limited_samples"] == 3
            assert result["diagnosis"]["provisional"]
            assert result["diagnosis"]["grade"] is None
            assert "cuerpos" in result["diagnosis"]["summary"]["caveat"]
            assert result["final_headers"]["cache-control"] == "no-store"
            assert len(result["diagnosis"]["findings"]) == 3
            assert len(calls) == len(closed) == 3
            assert 0 < int(polled.headers["retry-after"]) <= 300
            blocked = await client.post("/audits", json={"url": "https://owned.example/"})
            assert blocked.status_code == 429
            assert len(calls) == 3

    asyncio.run(scenario())


def test_failed_job_exposes_actual_remaining_wait_without_new_http():
    async def scenario():
        async def private_dns(host):
            return ["127.0.0.1"]

        async with api(no_network, resolver=private_dns) as (app, client):
            response = await client.post("/audits", json={"url": "https://owned.example/"})
            await app.state.audits.wait_idle()
            clock = app.state.audits.clock
            app.state.audits.clock = lambda: clock() + 120
            failed = await client.get(response.headers["location"])
            assert failed.json()["error"]["code"] == "non_public_target"
            assert 179 <= int(failed.headers["retry-after"]) <= 180

    asyncio.run(scenario())
