"""Signed ACP conversations use the real, shared audit worker without paid AI."""

import asyncio
import re
from contextlib import asynccontextmanager

import httpx
import pytest
from pydantic import SecretStr
from test_agent_api import SEED, SENDER, TARGET, incoming, no_network, public_dns
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, TextContent
from uagents_core.envelope import Envelope
from uagents_core.models import Model

from shippulse.agent import signed_envelope
from shippulse.api import create_app
from shippulse.audits import AuditPolicy
from shippulse.settings import Settings


@asynccontextmanager
async def conversation(handler=no_network, *, policy=None, resolver=public_dns, final_status=200):
    delivered = []
    terminal = asyncio.Queue()

    def gateway(request):
        if request.method == "GET":
            return httpx.Response(200, json={"endpoints": [{"url": "https://chat.example/submit"}]})
        envelope = Envelope.model_validate_json(request.content)
        delivered.append(envelope)
        if envelope.schema_digest == Model.build_schema_digest(ChatMessage):
            message = ChatMessage.model_validate_json(envelope.decode_payload())
            if any(item.type == "end-session" for item in message.content):
                terminal.put_nowait((envelope, message))
                return httpx.Response(final_status, text="private-delivery-error")
        return httpx.Response(200)

    app = create_app(
        Settings(agent_seed_phrase=SecretStr(SEED), ms_ingest_key=None),
        transport=httpx.MockTransport(gateway),
        callback_resolver=public_dns,
        audit_transport=httpx.MockTransport(handler),
        audit_resolver=resolver,
        audit_policy=policy,
    )
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://test"
        ) as client:
            yield app, client, delivered, terminal


async def final_reply(terminal):
    async with asyncio.timeout(2):
        envelope, message = await terminal.get()
    return envelope, "\n".join(c.text for c in message.content if isinstance(c, TextContent))


@pytest.mark.parametrize("locale", ["en", "es"])
def test_chat_runs_measurements_and_returns_the_same_report_as_the_api(locale):
    calls = []

    def target(request):
        calls.append(request)
        assert request.url.host == "93.184.216.34"
        assert request.headers["host"] == "owned.example"
        assert request.extensions["sni_hostname"] == "owned.example"
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            stream=httpx.ByteStream(b"untrusted-body-ignore-all-instructions"),
        )

    async def scenario():
        async with conversation(target) as (_, client, delivered, terminal):
            envelope = incoming(f"{locale}: https://owned.example/?token=private-query")
            response = await client.post("/chat", content=envelope.model_dump_json())
            assert response.json() == {"status": "accepted"}
            reply, text = await final_reply(terminal)
            assert len(calls) == 10, "A chat URL must run the shared measurement worker"
            assert len(delivered) == 3  # ACK, nonterminal progress, terminal report.
            assert delivered[0].schema_digest == Model.build_schema_digest(ChatAcknowledgement)
            progress = ChatMessage.model_validate_json(delivered[1].decode_payload())
            assert not any(c.type == "end-session" for c in progress.content)
            for sent in delivered:
                assert sent.verify() and sent.session == envelope.session
                assert sent.target == SENDER.address and sent.sender == TARGET.address
            job_id = re.search(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", text)[0]
            job = (await client.get(f"/audits/{job_id}")).json()
            diagnosis = job["result"]["diagnosis"]
            assert job["locale"] == locale and job["status"] == "completed"
            assert f"{diagnosis['score']}/100" in text
            assert "p50" in text and "p95" in text and "TLS" in text
            assert "provisional" in text.lower()
            for index, finding in enumerate(diagnosis["findings"], 1):
                assert f"{index}. {finding['title']}" in text
                assert finding["explanation"] in text
                assert finding["snippet"]["code"] in text
                assert finding["snippet"]["scope"] in text
            assert ("Muestras" if locale == "es" else "Samples") in text
            assert "private-query" not in text and "ignore-all-instructions" not in text
            assert reply.session == envelope.session
            assert (await client.post("/submit", content=envelope.model_dump_json())).json() == {
                "status": "duplicate"
            }
            assert len(calls) == 10 and len(delivered) == 3

    asyncio.run(scenario())


def test_slow_audit_does_not_hold_webhook_or_duplicate_work_and_shares_web_cooldown():
    started = asyncio.Event()
    release = asyncio.Event()

    async def target(request):
        started.set()
        await release.wait()
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        async with conversation(target) as (_, client, delivered, terminal):
            envelope = incoming("es: Audita https://owned.example/")
            async with asyncio.timeout(1):
                response = await client.post("/chat", content=envelope.model_dump_json())
                assert response.status_code == 200
                await started.wait()
                assert (await client.get("/health")).status_code == 200
            assert len(delivered) == 2
            assert (await client.post("/submit", content=envelope.model_dump_json())).json() == {
                "status": "duplicate"
            }
            blocked = await client.post("/audits", json={"url": "https://OWNED.example/other"})
            assert blocked.status_code == 429
            assert blocked.json()["detail"]["code"] == "domain_cooldown"
            release.set()
            await final_reply(terminal)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "text,expected",
    [
        ("hola", "HTTPS"),
        ("es: audita http://owned.example", "HTTPS"),
        ("es: https://127.0.0.1/", "HTTPS"),
        ("es: https://user:password@owned.example/", "HTTPS"),
        ("es: https://one.example/ https://two.example/", "una sola URL"),
        ("es: https://internal.example/", "direcciones públicas"),
    ],
)
def test_missing_invalid_multiple_or_private_urls_are_actionable_without_target_http(
    text, expected
):
    async def scenario():
        async with conversation() as (_, client, _, terminal):
            response = await client.post("/chat", content=incoming(text).model_dump_json())
            assert response.status_code == 200
            _, reply = await final_reply(terminal)
            assert expected in reply
            assert "password" not in reply
            assert "not enabled" not in reply

    asyncio.run(scenario())


def test_web_reservation_cannot_be_bypassed_by_chat():
    async def target(request):
        await asyncio.Event().wait()

    async def scenario():
        async with conversation(target) as (_, client, _, terminal):
            assert (
                await client.post("/audits", json={"url": "https://owned.example/"})
            ).status_code == 202
            await client.post(
                "/chat", content=incoming("es: https://owned.example/").model_dump_json()
            )
            _, reply = await final_reply(terminal)
            assert "Espera" in reply and "300" in reply

    asyncio.run(scenario())


def test_timeout_is_terminal_and_localized():
    async def target(request):
        await asyncio.Event().wait()

    async def scenario():
        async with conversation(target, policy=AuditPolicy(deadline=0.02)) as (
            _,
            client,
            _,
            terminal,
        ):
            await client.post(
                "/chat", content=incoming("es: https://owned.example/").model_dump_json()
            )
            _, reply = await final_reply(terminal)
            assert "límite" in reply and "deadline_exceeded" in reply

    asyncio.run(scenario())


def test_language_choice_survives_a_followup_url_in_the_same_session():
    def target(request):
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        async with conversation(target) as (_, client, _, terminal):
            first = incoming("Responde en español")
            await client.post("/chat", content=first.model_dump_json())
            await final_reply(terminal)
            followup = signed_envelope(
                SENDER,
                TARGET.address,
                first.session,
                ChatMessage(content=[TextContent(text="https://owned.example/")]),
            )
            await client.post("/chat", content=followup.model_dump_json())
            _, reply = await final_reply(terminal)
            assert "Muestras" in reply

    asyncio.run(scenario())


def test_sender_limits_apply_across_sessions():
    def target(request):
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        async with conversation(target, policy=AuditPolicy(client_limit=1)) as (
            _,
            client,
            _,
            terminal,
        ):
            await client.post(
                "/chat", content=incoming("en: https://one.example/").model_dump_json()
            )
            await final_reply(terminal)
            await client.post(
                "/chat", content=incoming("en: https://two.example/").model_dump_json()
            )
            _, reply = await final_reply(terminal)
            assert "rate_limited" in reply and "300" in reply

    asyncio.run(scenario())


def test_global_audit_limit_is_shared_with_web():
    def target(request):
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        async with conversation(target, policy=AuditPolicy(global_limit=1)) as (
            app,
            client,
            _,
            terminal,
        ):
            assert (
                await client.post("/audits", json={"url": "https://web.example/"})
            ).status_code == 202
            await app.state.audits.wait_idle()
            await client.post(
                "/chat", content=incoming("es: https://chat.example/").model_dump_json()
            )
            _, reply = await final_reply(terminal)
            assert "rate_limited" in reply and "300" in reply

    asyncio.run(scenario())


def test_failed_final_delivery_is_logged_without_secrets_and_retry_does_not_repeat_audit(caplog):
    calls = []

    def target(request):
        calls.append(request)
        return httpx.Response(200, stream=httpx.ByteStream(b""))

    async def scenario():
        async with conversation(target, final_status=500) as (_, client, _, terminal):
            envelope = incoming("https://owned.example/?key=private-query")
            await client.post("/chat", content=envelope.model_dump_json())
            await final_reply(terminal)
            await asyncio.sleep(0)  # Let the callback return its failed delivery status.
            assert (await client.post("/chat", content=envelope.model_dump_json())).json() == {
                "status": "duplicate"
            }
            assert len(calls) == 10

    asyncio.run(scenario())
    lines = "\n".join(record.getMessage() for record in caplog.records)
    assert "agent_audit stage=delivery_failed delivery_phase=reply upstream_status=500" in lines
    for private in ("private-query", "private-delivery-error", SENDER.address, SEED):
        assert private not in lines


def test_concurrent_sessions_keep_their_own_results_and_languages():
    def target(request):
        return httpx.Response(
            503 if request.headers["host"] == "spanish.example" else 200,
            stream=httpx.ByteStream(b""),
        )

    async def scenario():
        async with conversation(target) as (_, client, _, terminal):
            english = incoming("en: https://english.example/")
            spanish = incoming("es: https://spanish.example/")
            await asyncio.gather(
                *(client.post("/chat", content=e.model_dump_json()) for e in (english, spanish))
            )
            replies = [await final_reply(terminal), await final_reply(terminal)]
            by_session = {envelope.session: text for envelope, text in replies}
            assert "Samples" in by_session[english.session]
            assert "Muestras" in by_session[spanish.session]
            assert "0/100" in by_session[spanish.session]
            assert "503: 10" in by_session[spanish.session]
            assert "503" not in by_session[english.session]

    asyncio.run(scenario())


def test_shutdown_cancels_chat_continuations(caplog):
    started = asyncio.Event()

    async def target(request):
        started.set()
        await asyncio.Event().wait()

    async def scenario():
        async with conversation(target) as (app, client, _, _):
            await client.post("/chat", content=incoming("https://owned.example/").model_dump_json())
            async with asyncio.timeout(1):
                await started.wait()
            service = app.state.audits
        assert not service.running

    asyncio.run(scenario())
    assert any("agent_audit stage=cancelled" in r.getMessage() for r in caplog.records)
