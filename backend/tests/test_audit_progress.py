"""Progress reflects completed work, including failures, without extra target requests."""

import asyncio

import httpx
from test_audit_api import api


def test_polling_distinguishes_dns_https_and_completed_samples():
    resolving = asyncio.Event()
    allow_dns = asyncio.Event()
    first_request = asyncio.Event()
    allow_first = asyncio.Event()
    second_request = asyncio.Event()
    allow_second = asyncio.Event()
    calls = []

    async def dns(host):
        resolving.set()
        await allow_dns.wait()
        return ["93.184.216.34"]

    async def target(request):
        calls.append(request)
        if len(calls) == 1:
            first_request.set()
            await allow_first.wait()
        elif len(calls) == 2:
            second_request.set()
            await allow_second.wait()
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        from shippulse.audits import AuditPolicy

        async with api(target, policy=AuditPolicy(target_samples=3), resolver=dns) as (app, client):
            response = await client.post("/audits", json={"url": "https://owned.example/"})
            location = response.headers["location"]
            initial = response.json()
            assert initial["progress"] == {
                "samples_completed": 0,
                "samples_target": 3,
                "requests_used": 0,
                "request_limit": 20,
            }
            async with asyncio.timeout(1):
                await resolving.wait()
            waiting_dns = (await client.get(location)).json()
            assert waiting_dns["stage"] == "validating"
            assert waiting_dns["progress"]["requests_used"] == 0
            allow_dns.set()
            async with asyncio.timeout(1):
                await first_request.wait()
            checking_https = (await client.get(location)).json()
            assert checking_https["stage"] == "inspecting"
            assert checking_https["progress"]["samples_completed"] == 0
            assert checking_https["progress"]["requests_used"] == 1
            allow_first.set()
            async with asyncio.timeout(1):
                await second_request.wait()
            sampling = (await client.get(location)).json()
            assert sampling["stage"] == "measuring"
            assert sampling["progress"]["samples_completed"] == 1
            assert sampling["progress"]["requests_used"] == 2
            # More polling never starts a new sample or target request.
            await client.get(location)
            assert len(calls) == 2
            allow_second.set()
            await app.state.audits.wait_idle()
            terminal = (await client.get(location)).json()
            assert terminal["status"] == "completed"
            assert terminal["progress"]["samples_completed"] == 3
            assert terminal["progress"]["requests_used"] == len(calls) == 3
            assert terminal["result"]["measurements"]["samples_collected"] == 3

    asyncio.run(scenario())


def test_redirects_and_transport_failures_do_not_inflate_finished_sample_count():
    second_sample = asyncio.Event()
    release = asyncio.Event()
    calls = []

    async def target(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ConnectError("fixture", request=request)
        if len(calls) == 2:
            second_sample.set()
            await release.wait()
            return httpx.Response(302, headers={"location": "/final"}, stream=httpx.ByteStream(b""))
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        from shippulse.audits import AuditPolicy

        async with api(target, policy=AuditPolicy(target_samples=2)) as (app, client):
            response = await client.post("/audits", json={"url": "https://owned.example/"})
            location = response.headers["location"]
            async with asyncio.timeout(1):
                await second_sample.wait()
            current = (await client.get(location)).json()
            assert current["progress"]["samples_completed"] == 1  # failed sample finished
            assert current["progress"]["requests_used"] == 2
            release.set()
            await app.state.audits.wait_idle()
            final = (await client.get(location)).json()
            assert final["progress"]["samples_completed"] == 2
            assert final["progress"]["requests_used"] == 3  # includes redirect
            assert final["result"]["measurements"]["transport_errors"] == 1

    asyncio.run(scenario())


def test_partial_deadline_never_claims_every_sample_finished():
    calls = []

    async def target(request):
        calls.append(request)
        if len(calls) > 1:
            await asyncio.Event().wait()
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        from shippulse.audits import AuditPolicy

        async with api(target, policy=AuditPolicy(target_samples=3, deadline=0.1)) as (app, client):
            response = await client.post("/audits", json={"url": "https://owned.example/"})
            await app.state.audits.wait_idle()
            final = (await client.get(response.headers["location"])).json()
            assert final["status"] == "completed"
            assert final["result"]["measurements"]["partial"]
            assert final["progress"] == {
                "samples_completed": 1,
                "samples_target": 3,
                "requests_used": 2,
                "request_limit": 20,
            }

    asyncio.run(scenario())
