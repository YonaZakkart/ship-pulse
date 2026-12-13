"""Keep all target traffic bounded, pinned, and protected on each redirect."""

import asyncio
import gzip

import httpcore
import httpx
import pytest
from httpcore._backends.auto import AutoBackend
from test_agent_api import public_dns

from shippulse.audits import AuditFailure, AuditPolicy
from shippulse.inspection import NetworkInspector


def test_redirects_are_revalidated_and_queries_never_enter_results() -> None:
    requests: list[httpx.Request] = []
    claimed: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.host == "93.184.216.34"
        assert request.extensions["sni_hostname"] == request.headers["host"]
        assert "cookie" not in request.headers and "authorization" not in request.headers
        if len(requests) == 1:
            return httpx.Response(
                302,
                headers={
                    "location": "https://second.example/final?secret=redirect",
                    "set-cookie": "private=cookie",
                },
                stream=httpx.ByteStream(b""),
            )
        return httpx.Response(
            503, headers={"cache-control": "no-store"}, stream=httpx.ByteStream(b"body")
        )

    inspector = NetworkInspector(transport=httpx.MockTransport(respond), resolver=public_dns)
    result = asyncio.run(
        inspector.inspect("https://first.example/start?secret=input", claimed.append)
    )
    assert result.requests_used == 2
    assert [r.status_code for r in result.observations] == [302, 503]
    assert claimed == ["first.example", "second.example"]
    assert result.final_url == "https://second.example/final"
    assert "secret" not in result.model_dump_json() and "cookie" not in result.model_dump_json()


@pytest.mark.parametrize(
    "location,code",
    [
        ("https://internal.example/", "non_public_target"),
        ("http://second.example/", "invalid_redirect"),
        ("https://127.0.0.1/", "invalid_redirect"),
        ("https://first.example/", "redirect_loop"),
        ("https://[", "invalid_redirect"),
    ],
)
def test_unsafe_redirect_never_receives_a_request(location: str, code: str) -> None:
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(302, headers={"location": location}, stream=httpx.ByteStream(b""))

    inspector = NetworkInspector(transport=httpx.MockTransport(respond), resolver=public_dns)
    with pytest.raises(AuditFailure) as error:
        asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
    assert error.value.code == code and len(requests) == 1


def test_budget_counts_each_redirect_and_stops_before_extra_http() -> None:
    sent = []

    def respond(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(
            302, headers={"location": f"/hop{len(sent)}"}, stream=httpx.ByteStream(b"")
        )

    for policy, expected, code in [
        (AuditPolicy(), 4, "redirect_limit"),
        (AuditPolicy(max_requests=2), 2, "request_budget_exhausted"),
    ]:
        sent.clear()
        inspector = NetworkInspector(
            policy=policy, transport=httpx.MockTransport(respond), resolver=public_dns
        )
        with pytest.raises(AuditFailure) as error:
            asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
        assert error.value.code == code and len(sent) == expected


def test_raw_byte_limit_closes_response_without_decompressing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closed = []

    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"a" * 17
            raise AssertionError("Must stop consuming once the byte cap is reached")

        async def aclose(self):
            closed.append(True)

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, stream=Body())

    inspector = NetworkInspector(
        policy=AuditPolicy(byte_limit=16),
        transport=httpx.MockTransport(respond),
        resolver=public_dns,
    )
    result = asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
    assert result.observations[0].body_limited is True
    assert result.observations[0].response_bytes_raw == 16
    assert closed == [True]

    def forbidden_decode(*args, **kwargs):
        raise AssertionError("Audits must never decompress or retain remote bodies")

    monkeypatch.setattr("httpx._decoders.GZipDecoder.decode", forbidden_decode)
    bomb = gzip.compress(b"x" * 2_000_000)

    def compressed(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={"content-encoding": "gzip"}, stream=httpx.ByteStream(bomb)
        )

    inspector = NetworkInspector(transport=httpx.MockTransport(compressed), resolver=public_dns)
    result = asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
    assert result.observations[0].response_bytes_raw == len(bomb)
    assert "xxxxxxxxxx" not in result.model_dump_json()


def test_large_redirect_body_never_bypasses_private_target_validation():
    sent = []

    def respond(request):
        sent.append(request)
        return httpx.Response(
            302,
            headers={"content-length": "9999999", "location": "https://internal.example/"},
            stream=httpx.ByteStream(b""),
        )

    inspector = NetworkInspector(transport=httpx.MockTransport(respond), resolver=public_dns)
    with pytest.raises(AuditFailure, match="non_public_target"):
        asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
    assert len(sent) == 1


def test_real_http_transport_connects_only_to_the_validated_ip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connected = []

    async def connect(self, host, port, **kwargs):
        connected.append((host, port))
        raise httpcore.ConnectError("fixture failure, without a real socket")

    monkeypatch.setattr(AutoBackend, "connect_tcp", connect)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("ALL_PROXY", "http://127.0.0.1:9")
    inspector = NetworkInspector(resolver=public_dns)
    with pytest.raises(AuditFailure, match="http_error"):
        asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
    assert connected == [("93.184.216.34", 443)]


def test_declared_excess_keeps_headers_without_reading_and_closes_stream() -> None:
    closed = []

    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            raise AssertionError("Must not read oversized body")
            yield b""  # pragma: no cover

        async def aclose(self):
            closed.append(True)

    def respond(request):
        return httpx.Response(200, headers={"content-length": "1048577"}, stream=Body())

    inspector = NetworkInspector(transport=httpx.MockTransport(respond), resolver=public_dns)
    result = asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
    assert result.observations[0].body_limited is True
    assert result.observations[0].response_bytes_raw == 0
    assert result.observations[0].status_code == 200
    assert closed == [True]


def test_exact_declared_body_limit_is_not_reported_as_truncated():
    def respond(request):
        return httpx.Response(
            200, headers={"content-length": "16"}, stream=httpx.ByteStream(b"a" * 16)
        )

    inspector = NetworkInspector(
        policy=AuditPolicy(byte_limit=16),
        transport=httpx.MockTransport(respond),
        resolver=public_dns,
    )
    result = asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
    assert result.observations[0].response_bytes_raw == 16
    assert result.observations[0].body_limited is False


def test_same_host_redirect_rechecks_dns_before_connecting_again() -> None:
    resolutions = []
    requests = []

    async def rebind(host):
        resolutions.append(host)
        return ["93.184.216.34"] if len(resolutions) == 1 else ["127.0.0.1"]

    def respond(request):
        requests.append(request)
        return httpx.Response(302, headers={"location": "/another"}, stream=httpx.ByteStream(b""))

    inspector = NetworkInspector(transport=httpx.MockTransport(respond), resolver=rebind)
    with pytest.raises(AuditFailure, match="non_public_target"):
        asyncio.run(inspector.inspect("https://first.example/", lambda _: None))
    assert resolutions == ["first.example", "first.example"]
    assert len(requests) == 1 and requests[0].url.host == "93.184.216.34"
