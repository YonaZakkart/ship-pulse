"""Verify the Shipmas payload contract, privacy boundaries, and failure isolation."""

import asyncio
import hmac
import json
from contextlib import suppress
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from test_agent_api import SEED, SENDER, TARGET, incoming, no_network, public_dns
from uagents_core.contrib.protocols.chat import ChatAcknowledgement

from shippulse.agent import signed_envelope
from shippulse.api import create_app
from shippulse.settings import Settings
from shippulse.shipmas import INGEST_URL, PROJECT_ID, ShipmasTracker

TEST_KEY = "local-fixture-ingest-key"


async def stop(worker: asyncio.Task[None]) -> None:
    worker.cancel()
    with suppress(asyncio.CancelledError):
        await worker


def test_exact_hmac_payload_and_in_memory_deduplication() -> None:
    requests: list[httpx.Request] = []

    def ingest(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert str(request.url) == INGEST_URL
        assert request.headers["X-MS-Ingest-Key"] == TEST_KEY
        digest = hmac.digest(
            TEST_KEY.encode(), f"{PROJECT_ID}:fetch:{SENDER.address}".encode(), "sha256"
        ).hex()
        assert json.loads(request.content) == {
            "project_id": "shippulse-ac1683",
            "channel": "fetch",
            "hashed_person_id": f"u_{digest[:24]}",
        }
        assert SENDER.address.encode() not in request.content
        assert TEST_KEY.encode() not in request.content
        return httpx.Response(200)

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(ingest)) as client:
            tracker = ShipmasTracker(TEST_KEY, client)
            tracker.record(f" {SENDER.address} ")
            tracker.record(SENDER.address)
            worker = asyncio.create_task(tracker.run())
            try:
                await asyncio.wait_for(tracker.queue.join(), 1)
                tracker.record(SENDER.address)
                assert tracker.queue.empty()
                assert len(requests) == 1
            finally:
                await stop(worker)

    asyncio.run(scenario())


def test_disabled_empty_sender_and_queue_pressure_are_nonblocking() -> None:
    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(no_network)) as client:
            disabled = ShipmasTracker("  ", client)
            disabled.record("a-sender")
            assert not disabled.enabled and disabled.queue.empty()
            tracker = ShipmasTracker(TEST_KEY, client)
            tracker.record(" ")
            assert tracker.queue.empty()
            for index in range(200):
                tracker.record(f"sender-{index}")
            assert tracker.queue.qsize() == tracker.queue.maxsize
            assert len(tracker._pending) == tracker.queue.maxsize

    asyncio.run(scenario())


@pytest.mark.parametrize("status", [302, 401, 500])
def test_failures_do_not_retry_or_follow_redirects(status: int) -> None:
    requests: list[httpx.Request] = []

    def ingest(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert str(request.url) == INGEST_URL
        return httpx.Response(status, headers={"location": "https://untrusted.example/"})

    async def scenario() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(ingest), follow_redirects=True
        ) as client:
            tracker = ShipmasTracker(TEST_KEY, client)
            worker = asyncio.create_task(tracker.run())
            try:
                tracker.record(SENDER.address)
                await asyncio.wait_for(tracker.queue.join(), 1)
                assert len(requests) == 1
                assert not tracker._pending
                assert not tracker._seen
            finally:
                await stop(worker)

    asyncio.run(scenario())


def test_transport_failure_is_ignored_and_worker_survives() -> None:
    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("fixture failure", request=request)

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(broken)) as client:
            tracker = ShipmasTracker(TEST_KEY, client)
            worker = asyncio.create_task(tracker.run())
            try:
                tracker.record(SENDER.address)
                await asyncio.wait_for(tracker.queue.join(), 1)
                assert not worker.done()
            finally:
                await stop(worker)

    asyncio.run(scenario())


@pytest.mark.parametrize("delivered", [True, False])
def test_only_successful_new_chats_are_counted(delivered: bool) -> None:
    events: list[httpx.Request] = []

    def gateway(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200, json={"endpoints": [{"url": "https://agentverse.ai/v1/submit"}]}
            )
        return httpx.Response(200 if delivered else 503)

    def ingest(request: httpx.Request) -> httpx.Response:
        events.append(request)
        return httpx.Response(200)

    async def scenario() -> None:
        app = create_app(
            Settings(agent_seed_phrase=SecretStr(SEED), ms_ingest_key=SecretStr(TEST_KEY)),
            transport=httpx.MockTransport(gateway),
            telemetry_transport=httpx.MockTransport(ingest),
            callback_resolver=public_dns,
        )
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                health = await client.get("/health")
                assert health.json()["shipmas_tracking_enabled"] is True
                assert TEST_KEY not in health.text
                probe = await client.head("/chat", headers={"x-uagents-address": TARGET.address})
                assert probe.headers["x-uagents-status"] == "ready"
                assert app.state.shipmas.queue.empty()
                assert (await client.post("/chat", content="{}")).status_code == 422
                ack = signed_envelope(
                    SENDER,
                    TARGET.address,
                    uuid4(),
                    ChatAcknowledgement(acknowledged_msg_id=uuid4()),
                )
                assert (
                    await client.post("/chat", content=ack.model_dump_json())
                ).status_code == 200
                envelope = incoming()
                response = await client.post("/chat", content=envelope.model_dump_json())
                assert response.status_code == (200 if delivered else 502)
                if delivered:
                    again = await client.post("/chat", content=envelope.model_dump_json())
                    assert again.json()["status"] == "duplicate"
                await asyncio.wait_for(app.state.shipmas.queue.join(), 1)
                assert len(events) == (1 if delivered else 0)

    asyncio.run(scenario())


def test_pending_telemetry_does_not_delay_chat_or_shutdown() -> None:
    async def scenario() -> None:
        started = asyncio.Event()

        def gateway(request: httpx.Request) -> httpx.Response:
            if request.method == "GET":
                return httpx.Response(
                    200, json={"endpoints": [{"url": "https://agentverse.ai/v1/submit"}]}
                )
            return httpx.Response(200)

        async def slow_ingest(request: httpx.Request) -> httpx.Response:
            started.set()
            await asyncio.Event().wait()
            return httpx.Response(200)

        app = create_app(
            Settings(agent_seed_phrase=SecretStr(SEED), ms_ingest_key=SecretStr(TEST_KEY)),
            transport=httpx.MockTransport(gateway),
            telemetry_transport=httpx.MockTransport(slow_ingest),
            callback_resolver=public_dns,
        )
        async with asyncio.timeout(1):
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://test"
                ) as client:
                    response = await client.post("/chat", content=incoming().model_dump_json())
                    assert response.status_code == 200
                    await started.wait()
        # Lifespan also exits while the external request is still pending.

    asyncio.run(scenario())


def test_stalled_ingest_is_cancelled_by_the_delivery_deadline() -> None:
    async def stalled(request: httpx.Request) -> httpx.Response:
        await asyncio.Event().wait()
        return httpx.Response(200)

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(stalled)) as client:
            tracker = ShipmasTracker(TEST_KEY, client)
            worker = asyncio.create_task(tracker.run())
            try:
                tracker.record(SENDER.address)
                await asyncio.wait_for(tracker.queue.join(), 4)
                assert not tracker._pending
                assert not tracker._seen
                assert not worker.done()
            finally:
                await stop(worker)

    asyncio.run(scenario())


def test_malformed_header_key_does_not_kill_the_worker() -> None:
    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(no_network)) as client:
            # Header encoding rejects this before any real network request is possible.
            tracker = ShipmasTracker("invalid-fixture-é", client)
            worker = asyncio.create_task(tracker.run())
            try:
                tracker.record(SENDER.address)
                await asyncio.wait_for(tracker.queue.join(), 1)
                assert not worker.done()
                assert not tracker._seen
            finally:
                await stop(worker)

    asyncio.run(scenario())
