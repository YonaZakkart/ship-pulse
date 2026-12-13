"""Exercise admission, expiry and terminal states without external services."""

import asyncio

import httpx
import pytest
from test_agent_api import public_dns

from shippulse.audits import AuditPolicy, AuditRejected, AuditService
from shippulse.inspection import NetworkInspector


def test_atomic_admission_and_shared_domain_cooldown() -> None:
    async def scenario() -> None:
        service = AuditService()
        first = service.submit("https://Example.com/a?token=private", "en", "web:peer")
        assert first.status == "queued"
        assert first.url == "https://example.com/a"
        with pytest.raises(AuditRejected) as error:
            service.submit("https://example.com/b", "es", "agent:verified")
        assert error.value.code == "domain_cooldown"
        assert error.value.retry_after == 300
        assert service.get(first.id) == first

    asyncio.run(scenario())


def test_worker_timeout_shutdown_and_cleanup_release_capacity() -> None:
    async def scenario() -> None:
        started = asyncio.Event()

        async def blocked(url, claim, **kwargs):
            started.set()
            await asyncio.Event().wait()

        service = AuditService(policy=AuditPolicy(deadline=0.01))
        service.start(blocked)
        job = service.submit("https://one.example/", "en", "client")
        await service.wait_idle()
        assert service.get(job.id).error.code == "deadline_exceeded"
        await service.stop()

        started.clear()
        service = AuditService()
        service.start(blocked)
        running = service.submit("https://two.example/", "en", "client")
        queued = service.submit("https://three.example/", "es", "client")
        await started.wait()
        await service.stop()
        assert not service.running
        for job in [running, queued]:
            assert service.get(job.id).error.code == "service_shutdown"
        await service.wait_idle()

    asyncio.run(scenario())


def test_worker_completes_real_inspection_and_preserves_terminal_state() -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, stream=httpx.ByteStream(b"fixture"))

    async def scenario() -> None:
        service = AuditService()
        inspector = NetworkInspector(transport=httpx.MockTransport(respond), resolver=public_dns)
        service.start(inspector.inspect)
        job = service.submit("https://one.example/", "es", "client")
        try:
            await service.wait_idle()
            completed = service.get(job.id)
            assert completed.status == "completed"
            assert completed.started_at is not None and completed.finished_at is not None
            assert completed.result.requests_used == 1
            service.fail(job.id, "http_error")
            assert service.get(job.id) == completed
            completed.result.observations.clear()
            assert len(service.get(job.id).result.observations) == 1
        finally:
            await service.stop()

    asyncio.run(scenario())


def test_capacity_rate_and_terminal_ttl() -> None:
    async def scenario() -> None:
        now = [0.0]
        service = AuditService(
            policy=AuditPolicy(max_pending=1, max_records=1, ttl=10), clock=lambda: now[0]
        )
        job = service.submit("https://first.example/", "es", "client")
        with pytest.raises(AuditRejected):
            service.submit("https://second.example/", "en", "another")
        now[0] = 100
        assert service.get(job.id) is not None  # Active jobs never expire while queued.
        service.fail(job.id, "http_error")
        terminal = service.get(job.id)
        assert terminal.status == "failed" and terminal.error.code == "http_error"
        assert terminal.error.message != "The target could not be reached."
        service.fail(job.id, "deadline_exceeded")
        assert service.get(job.id) == terminal
        now[0] += 11
        assert service.get(job.id) is None

    asyncio.run(scenario())


def test_global_admission_is_atomic_across_callers() -> None:
    async def scenario():
        service = AuditService(policy=AuditPolicy(global_limit=1))

        async def submit(index):
            try:
                return service.submit(f"https://host{index}.example/", "en", f"client:{index}")
            except AuditRejected as error:
                return error

        results = await asyncio.gather(*(submit(index) for index in range(10)))
        assert sum(not isinstance(result, AuditRejected) for result in results) == 1
        assert all(
            result.code == "rate_limited" for result in results if isinstance(result, AuditRejected)
        )

    asyncio.run(scenario())


def test_redirect_domain_reservation_is_shared_with_agent_jobs() -> None:
    sent = []

    def respond(request):
        sent.append(request.headers["host"])
        headers = {"location": "https://second.example/"} if sent[-1] == "first.example" else {}
        return httpx.Response(
            302 if headers else 200, headers=headers, stream=httpx.ByteStream(b"")
        )

    async def scenario():
        service = AuditService()
        inspector = NetworkInspector(transport=httpx.MockTransport(respond), resolver=public_dns)
        service.start(inspector.inspect)
        first = service.submit("https://first.example/", "en", "web:peer")
        second = service.submit("https://second.example/", "en", "agent:verified")
        try:
            await service.wait_idle()
            assert service.get(first.id).error.code == "domain_cooldown"
            assert service.get(second.id).status == "completed"
            assert sent == ["first.example", "second.example"]
        finally:
            await service.stop()

    asyncio.run(scenario())


def test_deadline_cancels_stream_and_queued_jobs_expire_without_http() -> None:
    closed = []
    requests = []
    now = [0.0]

    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            await asyncio.Event().wait()
            yield b""

        async def aclose(self):
            closed.append(True)
            now[0] = 1.0  # Make queued expiry deterministic after cancellation.

    def respond(request):
        requests.append(request)
        return httpx.Response(200, stream=Body())

    async def scenario():
        policy = AuditPolicy(deadline=0.02)
        service = AuditService(policy=policy, clock=lambda: now[0])
        inspector = NetworkInspector(
            policy=policy, transport=httpx.MockTransport(respond), resolver=public_dns
        )
        service.start(inspector.inspect)
        first = service.submit("https://first.example/", "en", "client")
        queued = service.submit("https://second.example/", "en", "client")
        try:
            await service.wait_idle()
            assert service.get(first.id).error.code == "deadline_exceeded"
            assert service.get(queued.id).error.code == "deadline_exceeded"
            assert len(requests) == 1 and closed == [True]
        finally:
            await service.stop()

    asyncio.run(scenario())
