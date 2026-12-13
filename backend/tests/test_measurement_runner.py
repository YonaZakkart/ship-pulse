"""Sampling must share one request budget across every redirect and failure."""

import asyncio

import httpx
import pytest
from test_agent_api import public_dns

from shippulse.audits import AuditFailure, AuditPolicy
from shippulse.measurement import MeasurementRunner


def test_ten_samples_use_ten_requests_and_observed_statuses() -> None:
    sent = []

    def respond(request):
        sent.append(request)
        return httpx.Response(503 if len(sent) == 1 else 200, stream=httpx.ByteStream(b""))

    runner = MeasurementRunner(transport=httpx.MockTransport(respond), resolver=public_dns)
    result = asyncio.run(runner.inspect("https://sample.example/", lambda _: None))
    assert len(sent) == result.requests_used == 10
    assert result.kind == "audit" and result.measurements.samples_collected == 10
    assert result.measurements.http_errors == 1 and result.measurements.error_rate == 0.1
    assert result.measurements.status_counts == {"503": 1, "200": 9}
    assert not result.measurements.partial


def test_redirects_cannot_reset_the_twenty_request_budget() -> None:
    sent = []

    def respond(request):
        sent.append(request)
        if request.url.path == "/":
            return httpx.Response(
                302, headers={"location": "/middle"}, stream=httpx.ByteStream(b"")
            )
        if request.url.path == "/middle":
            return httpx.Response(302, headers={"location": "/final"}, stream=httpx.ByteStream(b""))
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    runner = MeasurementRunner(transport=httpx.MockTransport(respond), resolver=public_dns)
    result = asyncio.run(runner.inspect("https://sample.example/", lambda _: None))
    assert len(sent) == result.requests_used == 20
    assert result.measurements.samples_collected == 6
    assert result.measurements.partial and result.measurements.stop_reason == "request_budget"
    assert len(result.observations) == 20


def test_partial_deadline_keeps_real_measurements_and_closes_slow_stream() -> None:
    closed = []
    count = [0]

    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            await asyncio.Event().wait()
            yield b""

        async def aclose(self):
            closed.append(True)

    def respond(request):
        count[0] += 1
        return httpx.Response(200, stream=httpx.ByteStream(b"ok") if count[0] == 1 else Body())

    runner = MeasurementRunner(
        policy=AuditPolicy(deadline=0.03),
        transport=httpx.MockTransport(respond),
        resolver=public_dns,
    )
    result = asyncio.run(runner.inspect("https://sample.example/", lambda _: None))
    assert result.measurements.samples_collected == 1
    assert result.measurements.partial and result.measurements.stop_reason == "deadline"
    assert result.measurements.p95_ms is not None
    assert result.requests_used == 2 and closed == [True]


def test_transport_failures_consume_budget_and_security_failures_still_abort() -> None:
    sent = []

    def respond(request):
        sent.append(request)
        if len(sent) == 1:
            raise httpx.ConnectError("fixture secret", request=request)
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    runner = MeasurementRunner(transport=httpx.MockTransport(respond), resolver=public_dns)
    result = asyncio.run(runner.inspect("https://sample.example/", lambda _: None))
    assert result.requests_used == 10 and result.measurements.transport_errors == 1
    assert result.measurements.successful_samples == 9

    resolutions = []

    async def rebind(host):
        resolutions.append(host)
        return ["93.184.216.34"] if len(resolutions) == 1 else ["127.0.0.1"]

    runner = MeasurementRunner(transport=httpx.MockTransport(respond), resolver=rebind)
    with pytest.raises(AuditFailure, match="non_public_target"):
        asyncio.run(runner.inspect("https://sample.example/", lambda _: None))


def test_limited_redirect_is_counted_even_if_its_next_connection_fails():
    sent = []

    def respond(request):
        sent.append(request)
        if len(sent) == 1:
            return httpx.Response(
                302,
                headers={
                    "content-length": "9999999",
                    "location": "/final",
                },
                stream=httpx.ByteStream(b""),
            )
        if len(sent) == 2:
            raise httpx.ConnectError("fixture", request=request)
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    runner = MeasurementRunner(
        policy=AuditPolicy(target_samples=2),
        transport=httpx.MockTransport(respond),
        resolver=public_dns,
    )
    result = asyncio.run(runner.inspect("https://sample.example/", lambda _: None))
    assert result.measurements.transport_errors == 1
    assert result.measurements.successful_samples == 1
    assert result.measurements.body_limited_samples == 1


def test_tls_metadata_is_captured_before_stream_close() -> None:
    import ssl

    from shippulse.inspection import certificate_info

    class Certificate:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

        def getpeercert(self):
            return {"notAfter": "Dec 12 23:59:59 2027 GMT"}

    class Stream:
        def get_extra_info(self, name):
            assert name == "ssl_object"
            return Certificate()

    info = certificate_info(httpx.Response(200, extensions={"network_stream": Stream()}))
    assert info.verified is True and info.expires_at.year == 2027
    assert info.days_remaining is not None
    assert certificate_info(httpx.Response(200)).verified is None
