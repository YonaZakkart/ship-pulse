"""Do not advertise URL audits while the public service still runs the preview."""

import sys

import httpx
import pytest
from pydantic import SecretStr
from test_agent_api import SEED, TARGET

from shippulse import register
from shippulse.settings import Settings


def test_registration_requires_deployed_chat_audits(monkeypatch):
    def gateway(request):
        assert request.method == "GET" and request.url.path == "/health"
        return httpx.Response(
            200,
            json={
                "agent_address": TARGET.address,
                "stage": "audit-measurements",
                "audits_enabled": True,
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(gateway))
    monkeypatch.setattr(register.httpx, "Client", lambda **kwargs: client)
    monkeypatch.setattr(register, "Settings", lambda: Settings(agent_seed_phrase=SecretStr(SEED)))
    monkeypatch.setattr(sys, "argv", ["register", "--endpoint", "https://owned.example/chat"])
    with pytest.raises(SystemExit, match="Deploy the conversational auditor"):
        register.main()
