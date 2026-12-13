"""Exercise the real signed-envelope adapter with controlled gateway transport."""

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, TextContent
from uagents_core.envelope import Envelope
from uagents_core.identity import Identity
from uagents_core.models import Model

from shippulse.agent import URL_PROMPTS, signed_envelope
from shippulse.api import MAX_BODY_BYTES, create_app
from shippulse.delivery import REGISTRY
from shippulse.settings import Settings

SEED = "test-only-shippulse-identity-at-least-32-characters"
TARGET = Identity.from_seed(SEED, 0)
SENDER = Identity.from_seed("another-test-only-identity", 0)


def incoming(text: str = "hello") -> Envelope:
    message = ChatMessage(content=[TextContent(text=text)])
    return signed_envelope(SENDER, TARGET.address, uuid4(), message)


async def public_dns(hostname: str) -> list[str]:
    return (
        ["127.0.0.1"]
        if hostname in ("internal.example", "untrusted.example")
        else ["93.184.216.34"]
    )


@asynccontextmanager
async def client_for(
    handler: Callable[[httpx.Request], httpx.Response],
) -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(agent_seed_phrase=SecretStr(SEED), ms_ingest_key=None)
    app = create_app(settings, transport=httpx.MockTransport(handler), callback_resolver=public_dns)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield client


def no_network(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"Unexpected outbound request: {request.url}")


def test_health_and_audit_capability() -> None:
    async def scenario() -> None:
        async with client_for(no_network) as client:
            response = await client.get("/health")
            assert response.status_code == 200
            assert response.json()["agent_address"] == TARGET.address
            assert response.json()["audits_enabled"] is True
            assert response.json()["ai_enabled"] is False
            assert response.json()["scoring_version"] == "shippulse-3"
            assert response.json()["progress_enabled"] is True
            assert "seed" not in response.text
            assert (
                await client.post("/audits", json={"url": "http://example.com"})
            ).status_code == 422

    asyncio.run(scenario())


@pytest.mark.parametrize("text,locale", [("hello", "en"), ("es: prueba", "es"), ("hola", "es")])
@pytest.mark.parametrize("callback_host", ["agentverse.ai", "chat.example"])
def test_signed_ack_and_localized_reply(text: str, locale: str, callback_host: str) -> None:
    delivered: list[Envelope] = []
    envelope = incoming(text)

    def gateway(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            assert str(request.url) == REGISTRY + SENDER.address
            return httpx.Response(
                200, json={"endpoints": [{"url": f"https://{callback_host}/v1/submit"}]}
            )
        assert request.url.host == "93.184.216.34"
        assert request.headers["host"] == callback_host
        assert request.extensions["sni_hostname"] == callback_host
        delivered.append(Envelope.model_validate_json(request.content))
        return httpx.Response(200, json={})

    async def scenario() -> None:
        async with client_for(gateway) as client:
            response = await client.post("/chat", content=envelope.model_dump_json())
            assert response.status_code == 200, response.text
            assert len(delivered) == 2
            for reply in delivered:
                assert reply.verify()
                assert reply.session == envelope.session
                assert reply.target == SENDER.address
                assert reply.sender == TARGET.address
            assert delivered[0].schema_digest == Model.build_schema_digest(ChatAcknowledgement)
            reply = ChatMessage.model_validate_json(delivered[1].decode_payload())
            assert reply.content[0].text == URL_PROMPTS[locale]
            assert reply.content[-1].type == "end-session"
            # A retry must not deliver the pair twice.
            again = await client.post("/submit", content=envelope.model_dump_json())
            assert again.json()["status"] == "duplicate"
            assert len(delivered) == 2

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "mutation,status",
    [
        ("unsigned", 401),
        ("tampered", 401),
        ("target", 400),
        ("expired", 400),
        ("schema", 400),
        ("payload", 422),
        ("empty", 422),
        ("long", 422),
    ],
)
def test_rejects_unusable_envelopes_without_egress(mutation: str, status: int) -> None:
    envelope = incoming(
        "" if mutation == "empty" else "x" * 4001 if mutation == "long" else "hello"
    )
    if mutation == "unsigned":
        envelope.signature = None
    elif mutation == "tampered":
        envelope.encode_payload('{"modified": true}')
    else:
        if mutation == "target":
            envelope.target = SENDER.address
        elif mutation == "expired":
            envelope.expires = int(time.time()) - 1
        elif mutation == "schema":
            envelope.schema_digest = "model:unknown"
        elif mutation == "payload":
            envelope.encode_payload("invalid-json")
        envelope.sign(SENDER)

    async def scenario() -> None:
        async with client_for(no_network) as client:
            response = await client.post("/chat", content=envelope.model_dump_json())
            assert response.status_code == status, response.text

    asyncio.run(scenario())


def test_invalid_json_and_bounded_body() -> None:
    async def scenario() -> None:
        async with client_for(no_network) as client:
            assert (await client.post("/chat", content="{}")).status_code == 422
            assert (await client.post("/chat", content="not-json")).status_code == 422
            response = await client.post("/chat", content=b"x" * (MAX_BODY_BYTES + 1))
            assert response.status_code == 413

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://agentverse.ai/submit",
        "https://127.0.0.1/",
        "https://internal.example/",
        "https://agentverse.ai:8443/",
        "https://user:password@agentverse.ai/",
        "https://agentverse.ai/#fragment",
    ],
)
def test_rejects_untrusted_callback_endpoints(endpoint: str) -> None:
    def registry(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(200, json={"endpoints": [{"url": endpoint}]})

    async def scenario() -> None:
        async with client_for(registry) as client:
            response = await client.post("/chat", content=incoming().model_dump_json())
            assert response.status_code == 502

    asyncio.run(scenario())


def test_acknowledgements_do_not_trigger_reply_loops() -> None:
    acknowledgement = ChatAcknowledgement(acknowledged_msg_id=uuid4())
    envelope = signed_envelope(SENDER, TARGET.address, uuid4(), acknowledgement)

    async def scenario() -> None:
        async with client_for(no_network) as client:
            response = await client.post("/chat", content=envelope.model_dump_json())
            assert response.json()["status"] == "acknowledged"

    asyncio.run(scenario())


def test_gateway_redirects_are_not_followed() -> None:
    calls = 0

    def gateway(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if request.method == "GET":
            return httpx.Response(
                200, json={"endpoints": [{"url": "https://agentverse.ai/v1/submit"}]}
            )
        return httpx.Response(302, headers={"location": "https://127.0.0.1/"})

    async def scenario() -> None:
        async with client_for(gateway) as client:
            response = await client.post("/chat", content=incoming().model_dump_json())
            assert response.status_code == 502
            assert calls == 2

    asyncio.run(scenario())


def test_registry_response_is_bounded() -> None:
    def registry(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b" " * 131073)

    async def scenario() -> None:
        async with client_for(registry) as client:
            assert (
                await client.post("/chat", content=incoming().model_dump_json())
            ).status_code == 502

    asyncio.run(scenario())


@pytest.mark.parametrize("path", ["/chat", "/submit"])
@pytest.mark.parametrize(
    "address,status",
    [
        (TARGET.address, "ready"),
        (SENDER.address, "not-ready"),
        (None, "indeterminate"),
    ],
)
def test_agentverse_readiness_probe(path: str, address: str | None, status: str) -> None:
    async def scenario() -> None:
        async with client_for(no_network) as client:
            headers = {"x-uagents-address": address} if address is not None else {}
            response = await client.head(path, headers=headers)
            assert response.status_code == 200
            assert response.headers["x-uagents-status"] == status
            assert response.content == b""
            if status == "ready":
                assert response.headers["x-uagents-response-time-hint"] == "15"
            else:
                assert "x-uagents-response-time-hint" not in response.headers

    asyncio.run(scenario())


def test_readiness_does_not_advertise_an_inactive_application() -> None:
    async def scenario() -> None:
        app = create_app(
            Settings(agent_seed_phrase=SecretStr(SEED), ms_ingest_key=None),
            transport=httpx.MockTransport(no_network),
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            headers = {"x-uagents-address": TARGET.address}
            before = await client.head("/chat", headers=headers)
            assert before.headers["x-uagents-status"] == "not-ready"
            async with app.router.lifespan_context(app):
                running = await client.head("/chat", headers=headers)
                assert running.headers["x-uagents-status"] == "ready"
            after = await client.head("/chat", headers=headers)
            assert after.headers["x-uagents-status"] == "not-ready"
            assert "x-uagents-response-time-hint" not in after.headers

    asyncio.run(scenario())
