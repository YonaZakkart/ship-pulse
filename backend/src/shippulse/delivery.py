"""Reply to the verified sender's registered, public HTTPS callback."""

import httpx
from pydantic import BaseModel, Field
from uagents_core.contrib.protocols.chat import ChatAcknowledgement
from uagents_core.envelope import Envelope
from uagents_core.models import Model

from shippulse.callbacks import CallbackError, Resolver, pin_callback, resolve_addresses

REGISTRY = "https://agentverse.ai/v1/almanac/agents/"
MAX_RESPONSE_BYTES = 131_072


class DeliveryError(Exception):
    """The registered sender has no usable gateway or could not receive its reply."""

    def __init__(self, reason: str, phase: str, status_code: int | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.phase = phase
        self.status_code = status_code


class Endpoint(BaseModel):
    url: str = Field(max_length=2048)


class AgentRecord(BaseModel):
    endpoints: list[Endpoint] = Field(default_factory=list, max_length=32)


class AgentverseDelivery:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        resolver: Resolver = resolve_addresses,
        callback_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.client = client
        self.resolver = resolver
        self.callback_transport = callback_transport

    async def send(self, envelopes: list[Envelope]) -> None:
        """Resolve a verified sender once, then deliver ACK and reply in order."""
        phase = "registry"
        try:
            async with self.client.stream("GET", REGISTRY + envelopes[0].target) as response:
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise DeliveryError("registry_response_too_large", phase)
            record = AgentRecord.model_validate_json(body)
            phase = "callback_resolution"
            endpoint = None
            reason = "sender_has_no_endpoints"
            for entry in record.endpoints:
                try:
                    endpoint = await pin_callback(entry.url, self.resolver)
                    break
                except CallbackError as error:
                    reason = str(error)
            if endpoint is None:
                raise DeliveryError(reason, phase)
            # A new pool per delivery prevents sharing a TLS connection between
            # different callback hostnames that happen to resolve to the same IP.
            async with httpx.AsyncClient(
                timeout=5,
                follow_redirects=False,
                trust_env=False,
                transport=self.callback_transport,
                limits=httpx.Limits(max_connections=1, max_keepalive_connections=1),
            ) as callback:
                for envelope in envelopes:
                    phase = (
                        "ack"
                        if envelope.schema_digest == Model.build_schema_digest(ChatAcknowledgement)
                        else "reply"
                    )
                    async with callback.stream(
                        "POST",
                        endpoint.url,
                        content=envelope.model_dump_json(),
                        headers={
                            "content-type": "application/json",
                            "host": endpoint.hostname,
                        },
                        extensions={"sni_hostname": endpoint.hostname},
                    ) as response:
                        response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise DeliveryError("upstream_http_error", phase, error.response.status_code) from error
        except httpx.HTTPError as error:
            raise DeliveryError("upstream_transport_error", phase) from error
        except ValueError as error:
            raise DeliveryError("registry_invalid_response", phase) from error
