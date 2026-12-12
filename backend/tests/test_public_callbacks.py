"""Registered HTTPS callbacks can live outside the Agentverse gateway."""

# The network doubles implement HTTPCore's timeout-bearing backend interface.
# ruff: noqa: ASYNC109

import asyncio
import ssl

import httpcore
import httpx
import pytest
from httpcore._backends.auto import AutoBackend
from test_agent_api import SENDER, TARGET, incoming, public_dns
from uagents_core.contrib.protocols.chat import ChatMessage

from shippulse.agent import responses
from shippulse.callbacks import CallbackError, callback_url, pin_callback
from shippulse.delivery import AgentverseDelivery, DeliveryError


def test_registered_external_callback_receives_signed_ack_and_reply() -> None:
    sent: list[httpx.Request] = []
    envelope = incoming("es: Comprueba la conexión")

    def gateway(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={"endpoints": [{"url": "https://chat.example/submit"}]})
        sent.append(request)
        return httpx.Response(200)

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(gateway)) as client:
            delivery = AgentverseDelivery(
                client, resolver=public_dns, callback_transport=httpx.MockTransport(gateway)
            )
            await delivery.send(
                responses(
                    TARGET, envelope, ChatMessage.model_validate_json(envelope.decode_payload())
                )
            )

    asyncio.run(scenario())
    assert len(sent) == 2
    assert SENDER.address.encode() in sent[0].content
    assert all(request.url.host == "93.184.216.34" for request in sent)
    assert all(request.headers["host"] == "chat.example" for request in sent)
    assert all(request.extensions["sni_hostname"] == "chat.example" for request in sent)


@pytest.mark.parametrize(
    "url",
    [
        "http://chat.example/submit",
        "https://127.0.0.1/",
        "https://[::1]/",
        "https://169.254.169.254/",
        "https://2130706433/",
        "https://localhost/",
        "https://user:pass@chat.example/",
        "https://@chat.example/",
        "https://chat.example:8443/",
        "https://chat.example/#fragment",
        "https://chat.example/\\@localhost/",
        "https://chat.example/\nsubmit",
        "https://bad_host.example/",
        "https://-bad.example/",
    ],
)
def test_unsafe_url_fails_before_dns(url: str) -> None:
    with pytest.raises(CallbackError, match="invalid_callback_url"):
        callback_url(url)


@pytest.mark.parametrize(
    "addresses",
    [
        [],
        ["127.0.0.1"],
        ["10.0.0.1"],
        ["169.254.169.254"],
        ["100.64.0.1"],
        ["192.0.2.1"],
        ["224.0.0.1"],
        ["::1"],
        ["fc00::1"],
        ["fe80::1"],
        ["::ffff:127.0.0.1"],
        ["::ffff:93.184.216.34"],
        ["2001:db8::1"],
        ["93.184.216.34", "127.0.0.1"],
        ["93.184.216.34", "::1"],
        ["not-an-IP"],
    ],
)
def test_dns_rejects_every_nonpublic_or_mixed_answer(addresses: list[str]) -> None:
    async def resolve(hostname: str) -> list[str]:
        return addresses

    with pytest.raises(CallbackError):
        asyncio.run(pin_callback("https://chat.example/submit", resolve))


def test_idna_query_and_public_ipv6_are_preserved() -> None:
    async def resolve(hostname: str) -> list[str]:
        assert hostname == "xn--bcher-kva.example"
        return ["2001:4860:4860::8888"]

    pinned = asyncio.run(pin_callback("https://bücher.example:443/submit?token=fixture", resolve))
    assert pinned.hostname == "xn--bcher-kva.example"
    assert pinned.url.host == "2001:4860:4860::8888"
    assert pinned.url.query == b"token=fixture"


def test_dns_errors_and_timeout_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shippulse.callbacks.DNS_TIMEOUT", 0.01)

    async def missing(hostname: str) -> list[str]:
        raise OSError("private-error-text")

    async def slow(hostname: str) -> list[str]:
        await asyncio.sleep(1)
        return ["93.184.216.34"]

    for resolver in [missing, slow]:
        with pytest.raises(CallbackError, match="callback_dns_unavailable"):
            asyncio.run(pin_callback("https://chat.example/submit", resolver))


def test_actual_httpcore_connection_uses_validated_ip_host_and_verified_tls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connected: list[str] = []
    tls_names: list[str] = []
    written: list[bytes] = []
    resolutions: list[str] = []
    hosts = iter(["chat.example", "another.example"])

    class Stream(httpcore.AsyncNetworkStream):
        async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
            return b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"

        async def write(self, buffer: bytes, timeout: float | None = None) -> None:
            written.append(buffer)

        async def aclose(self) -> None:
            pass

        async def start_tls(self, ssl_context, server_hostname=None, timeout=None):
            assert ssl_context.verify_mode == ssl.CERT_REQUIRED
            assert ssl_context.check_hostname
            tls_names.append(server_hostname)
            return self

        def get_extra_info(self, info: str):
            return False if info == "is_readable" else None

    async def connect(self, host, port, timeout=None, local_address=None, socket_options=None):
        assert port == 443
        connected.append(host)
        return Stream()

    async def resolve(hostname: str) -> list[str]:
        # A second DNS lookup could return an internal IP: the HTTP client must
        # connect to the first answer without re-resolving the original hostname.
        resolutions.append(hostname)
        return ["93.184.216.34"] if resolutions.count(hostname) == 1 else ["127.0.0.1"]

    def registry(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(200, json={"endpoints": [{"url": f"https://{next(hosts)}/submit"}]})

    monkeypatch.setattr(AutoBackend, "connect_tcp", connect)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("ALL_PROXY", "http://127.0.0.1:9")

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(registry)) as client:
            delivery = AgentverseDelivery(client, resolver=resolve)
            for _ in range(2):
                envelope = incoming()
                await delivery.send(
                    responses(
                        TARGET, envelope, ChatMessage.model_validate_json(envelope.decode_payload())
                    )
                )

    asyncio.run(scenario())
    assert connected and set(connected) == {"93.184.216.34"}
    assert list(dict.fromkeys(tls_names)) == ["chat.example", "another.example"]
    assert resolutions == ["chat.example", "another.example"]
    assert any(b"host: chat.example\r\n" in data.lower() for data in written)
    assert any(b"host: another.example\r\n" in data.lower() for data in written)


@pytest.mark.parametrize("endpoints", [[], [{"url": "https://internal.example/submit"}]])
def test_missing_or_unsafe_endpoints_never_receive_a_post(endpoints: list[dict[str, str]]) -> None:
    def registry(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(200, json={"endpoints": endpoints})

    async def scenario() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(registry)) as client:
            delivery = AgentverseDelivery(
                client, resolver=public_dns, callback_transport=httpx.MockTransport(registry)
            )
            envelope = incoming()
            with pytest.raises(DeliveryError) as error:
                await delivery.send(
                    responses(
                        TARGET, envelope, ChatMessage.model_validate_json(envelope.decode_payload())
                    )
                )
            assert error.value.phase == "callback_resolution"
            assert error.value.reason == (
                "callback_nonpublic_address" if endpoints else "sender_has_no_endpoints"
            )

    asyncio.run(scenario())
