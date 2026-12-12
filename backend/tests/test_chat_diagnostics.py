"""Chat failures must be diagnosable without logging conversation data or credentials."""

import asyncio
import logging

import httpx
import pytest
from test_agent_api import SEED, SENDER, TARGET, client_for, incoming, no_network


@pytest.mark.parametrize("path", ["/chat", "/submit"])
def test_logs_received_and_rejected_messages_without_private_data(
    caplog: pytest.LogCaptureFixture, path: str
) -> None:
    caplog.set_level(logging.INFO, logger="shippulse.chat")
    envelope = incoming("private conversation fixture")
    envelope.signature = None

    async def scenario() -> None:
        async with client_for(no_network) as client:
            response = await client.post(
                path + "?private_query=fixture-query-secret",
                content=envelope.model_dump_json(),
                headers={"x-uagents-connection": "sync", "authorization": "fixture-auth-secret"},
            )
            assert response.status_code == 401

    asyncio.run(scenario())
    records = [r for r in caplog.records if r.name == "shippulse.chat"]
    assert len(records) == 1
    line = records[0].getMessage()
    assert f"method=POST path={path} http_status=401" in line
    assert "mode=sync stage=signature sender_kind=agent signed=false" in line
    for private in [
        "private conversation",
        "fixture-query-secret",
        "fixture-auth-secret",
        SEED,
        SENDER.address,
        TARGET.address,
    ]:
        assert private not in line


@pytest.mark.parametrize(
    "failure,phase,upstream_status,reason",
    [
        ("registry", "registry", "403", "upstream_http_error"),
        ("ack", "ack", "406", "upstream_http_error"),
        ("reply", "reply", "500", "upstream_http_error"),
        ("callback", "callback_resolution", "none", "sender_requires_agentverse_gateway"),
        ("transport", "ack", "none", "upstream_transport_error"),
    ],
)
def test_delivery_logs_distinguish_failures_without_remote_details(
    caplog: pytest.LogCaptureFixture,
    failure: str,
    phase: str,
    upstream_status: str,
    reason: str,
) -> None:
    caplog.set_level(logging.INFO, logger="shippulse.chat")
    deliveries = 0

    def gateway(request: httpx.Request) -> httpx.Response:
        nonlocal deliveries
        if request.method == "GET":
            if failure == "registry":
                return httpx.Response(403, text="private-registry-error")
            host = "untrusted.example" if failure == "callback" else "agentverse.ai"
            return httpx.Response(
                200, json={"endpoints": [{"url": f"https://{host}/submit?key=private-key"}]}
            )
        deliveries += 1
        if failure == "transport":
            raise httpx.ConnectError("private-transport-error", request=request)
        status = 406 if failure == "ack" else 500 if deliveries == 2 else 200
        return httpx.Response(status, text="private-upstream-error")

    async def scenario() -> None:
        async with client_for(gateway) as client:
            response = await client.post("/chat", content=incoming().model_dump_json())
            assert response.status_code == 502
            assert response.json()["detail"] == "agent_delivery_unavailable"

    asyncio.run(scenario())
    records = [r for r in caplog.records if r.name == "shippulse.chat"]
    assert len(records) == 1
    line = records[0].getMessage()
    assert "http_status=502 mode=async stage=delivery sender_kind=agent signed=true" in line
    assert f"delivery_phase={phase} upstream_status={upstream_status} reason={reason}" in line
    for private in ["private-", "https://", SENDER.address, SEED]:
        assert private not in line


def test_readiness_is_logged_but_health_is_quiet(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="shippulse.chat")

    async def scenario() -> None:
        async with client_for(no_network) as client:
            await client.get("/health")
            response = await client.head("/chat", headers={"x-uagents-address": TARGET.address})
            assert response.headers["x-uagents-status"] == "ready"

    asyncio.run(scenario())
    records = [r for r in caplog.records if r.name == "shippulse.chat"]
    assert len(records) == 1
    assert "method=HEAD path=/chat http_status=200" in records[0].getMessage()
    assert TARGET.address not in records[0].getMessage()


def test_success_is_observable_without_conversation_data(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="shippulse.chat")

    def gateway(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200, json={"endpoints": [{"url": "https://agentverse.ai/v1/submit"}]}
            )
        return httpx.Response(200)

    async def scenario() -> None:
        async with client_for(gateway) as client:
            response = await client.post(
                "/chat", content=incoming("private-success-fixture").model_dump_json()
            )
            assert response.json() == {"status": "accepted"}

    asyncio.run(scenario())
    lines = [r.getMessage() for r in caplog.records if r.name == "shippulse.chat"]
    assert len(lines) == 1
    assert "http_status=200 mode=async stage=accepted" in lines[0]
    assert "private-success-fixture" not in lines[0]
    assert SENDER.address not in lines[0]


def test_unsigned_user_failure_is_identifiable(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="shippulse.chat")
    envelope = incoming()
    envelope.sender = "user" + "a" * 40
    envelope.signature = None

    async def scenario() -> None:
        async with client_for(no_network) as client:
            response = await client.post("/chat", content=envelope.model_dump_json())
            assert response.status_code == 401

    asyncio.run(scenario())
    lines = [r.getMessage() for r in caplog.records if r.name == "shippulse.chat"]
    assert len(lines) == 1
    assert "stage=signature sender_kind=user signed=false" in lines[0]
    assert envelope.sender not in lines[0]
