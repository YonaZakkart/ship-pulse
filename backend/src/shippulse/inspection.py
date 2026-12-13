"""Inspect a public HTTPS response with a hard request/byte budget and manual redirects."""

import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import urljoin

import httpx

from shippulse.audits import (
    AuditFailure,
    AuditPolicy,
    ErrorCode,
    InspectionResult,
    Observation,
    ProgressReporter,
    public_url,
)
from shippulse.callbacks import (
    CallbackError,
    PinnedCallback,
    Resolver,
    callback_url,
    pin_callback,
    resolve_addresses,
)
from shippulse.reports import TLSInfo

HEADERS = (
    "strict-transport-security",
    "x-content-type-options",
    "content-security-policy",
    "access-control-allow-origin",
    "cache-control",
    "etag",
    "content-encoding",
    "content-type",
    "content-length",
    "vary",
    "last-modified",
)
REDIRECTS = {301, 302, 303, 307, 308}


@dataclass
class RequestBudget:
    limit: int
    used: int = 0
    responses: list[Observation] = field(default_factory=list)

    def take(self) -> None:
        if self.used >= self.limit:
            raise AuditFailure("request_budget_exhausted")
        self.used += 1


def certificate_info(response: httpx.Response) -> TLSInfo:
    stream = response.extensions.get("network_stream")
    if stream is None:
        return TLSInfo()
    try:
        obj = stream.get_extra_info("ssl_object")
        if obj is None:
            return TLSInfo()
        context = obj.context
        verified = context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
        certificate = obj.getpeercert()
        expires = certificate.get("notAfter") if certificate else None
        if not expires:
            return TLSInfo(verified=verified)
        expiry = datetime.fromtimestamp(ssl.cert_time_to_seconds(expires), UTC)
        days = (expiry - datetime.now(UTC)).total_seconds() / 86400
        return TLSInfo(verified=verified, expires_at=expiry, days_remaining=round(days, 3))
    except (AttributeError, ValueError, TypeError, OverflowError):
        return TLSInfo()


class NetworkInspector:
    def __init__(
        self,
        *,
        policy: AuditPolicy | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        resolver: Resolver = resolve_addresses,
    ) -> None:
        self.policy = policy or AuditPolicy()
        self.transport = transport
        self.resolver = resolver

    async def inspect(
        self,
        url: str,
        claim_domain: Callable[[str], None],
        *,
        budget: RequestBudget | None = None,
        time_budget: float | None = None,
        progress: ProgressReporter | None = None,
    ) -> InspectionResult:
        budget = budget or RequestBudget(self.policy.max_requests)
        observations: list[Observation] = []
        seen: set[str] = set()
        current = url
        while True:
            try:
                parsed = callback_url(current)
            except CallbackError as error:
                raise AuditFailure("invalid_redirect" if observations else "invalid_url") from error
            current = str(parsed)
            if current in seen:
                raise AuditFailure("redirect_loop")
            seen.add(current)
            if budget.used >= budget.limit:
                raise AuditFailure("request_budget_exhausted")
            claim_domain(parsed.raw_host.decode("ascii"))
            if progress:
                progress("validating", requests_used=budget.used)
            try:
                endpoint = await pin_callback(current, self.resolver)
            except CallbackError as error:
                code: ErrorCode = (
                    "non_public_target"
                    if str(error) == "callback_nonpublic_address"
                    else "dns_unavailable"
                )
                raise AuditFailure(code) from error
            budget.take()
            if progress:
                progress("inspecting", requests_used=budget.used)
            observation, location = await self._request(current, endpoint)
            observations.append(observation)
            budget.responses.append(observation)
            if observation.status_code not in REDIRECTS:
                return InspectionResult(
                    final_url=public_url(current),
                    requests_used=len(observations),
                    observations=observations,
                )
            if len(observations) > self.policy.max_redirects:
                raise AuditFailure("redirect_limit")
            if not location or len(location) > 2048:
                raise AuditFailure("invalid_redirect")
            try:
                current = urljoin(current, location)
            except ValueError as error:
                raise AuditFailure("invalid_redirect") from error

    async def _request(self, url: str, endpoint: PinnedCallback) -> tuple[Observation, str | None]:
        started = time.monotonic()
        try:
            # Separate pools also prevent cookies or TLS sessions crossing a
            # redirect's origin. No user headers or credentials are forwarded.
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(10, connect=5, write=5, pool=5),
                follow_redirects=False,
                trust_env=False,
                transport=self.transport,
                limits=httpx.Limits(max_connections=1, max_keepalive_connections=0),
            ) as client:
                async with client.stream(
                    "GET",
                    endpoint.url,
                    headers={
                        "host": endpoint.hostname,
                        "accept-encoding": "identity",
                        "user-agent": "ShipPulse/0.1",
                    },
                    extensions={"sni_hostname": endpoint.hostname},
                ) as response:
                    tls = certificate_info(response)
                    try:
                        declared = int(response.headers.get("content-length", "0"))
                    except ValueError:
                        declared = 0
                    received = 0
                    body_limited = declared > self.policy.byte_limit
                    # Read raw bytes: content decoders never run, including when
                    # a server ignores Accept-Encoding: identity. Retain no body.
                    if not body_limited:
                        async for chunk in response.aiter_raw(
                            chunk_size=min(16_384, self.policy.byte_limit)
                        ):
                            received += len(chunk)
                            if received >= self.policy.byte_limit:
                                body_limited = declared != received
                                break
                    observation = Observation(
                        url=public_url(url),
                        status_code=response.status_code,
                        http_version=response.http_version,
                        elapsed_ms=round((time.monotonic() - started) * 1000, 3),
                        response_bytes_raw=received,
                        body_limited=body_limited,
                        tls=tls,
                        headers={
                            key: response.headers[key][:1024]
                            for key in HEADERS
                            if key in response.headers
                        },
                    )
                    return observation, response.headers.get("location")
        except httpx.HTTPError as error:
            raise AuditFailure("http_error") from error
