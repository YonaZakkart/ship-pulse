"""Reply through trusted Agentverse gateways, never through arbitrary callback URLs."""

from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, Field
from uagents_core.envelope import Envelope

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


def trusted_gateway(url: str) -> bool:
    """Only first-party HTTPS gateways are eligible in the connection spike."""
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https"
            and parsed.hostname == "agentverse.ai"
            and parsed.port in (None, 443)
            and not parsed.username
            and not parsed.password
            and not parsed.fragment
        )
    except ValueError:
        return False


class AgentverseDelivery:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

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
            endpoint = next(
                (entry.url for entry in record.endpoints if trusted_gateway(entry.url)), None
            )
            if endpoint is None:
                raise DeliveryError("sender_requires_agentverse_gateway", "callback_resolution")
            for index, envelope in enumerate(envelopes):
                phase = "ack" if index == 0 else "reply"
                async with self.client.stream(
                    "POST",
                    endpoint,
                    content=envelope.model_dump_json(),
                    headers={"content-type": "application/json"},
                ) as response:
                    response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise DeliveryError("upstream_http_error", phase, error.response.status_code) from error
        except httpx.HTTPError as error:
            raise DeliveryError("upstream_transport_error", phase) from error
        except ValueError as error:
            raise DeliveryError("registry_invalid_response", phase) from error
