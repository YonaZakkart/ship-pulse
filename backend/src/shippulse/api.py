"""Single-process FastAPI service with a bounded Agent Chat Protocol adapter."""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from pydantic.v1 import ValidationError as LegacyValidationError
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, TextContent
from uagents_core.envelope import Envelope
from uagents_core.identity import Identity
from uagents_core.models import Model

from shippulse.admission import Admission
from shippulse.agent import PROGRESS, ConversationLocales, audit_input, responses
from shippulse.audits import (
    AuditErrorResponse,
    AuditJob,
    AuditPolicy,
    AuditRejected,
    AuditRequest,
    AuditService,
    Locale,
    audit_error,
)
from shippulse.callbacks import Resolver, resolve_addresses
from shippulse.chat import ChatAudits
from shippulse.delivery import AgentverseDelivery, DeliveryError
from shippulse.diagnostics import ChatDiagnostics
from shippulse.measurement import MeasurementRunner
from shippulse.reports import SCORING_VERSION
from shippulse.settings import Settings
from shippulse.shipmas import ShipmasTracker

MAX_BODY_BYTES = 65_536
AUDIT_INPUT_TIMEOUT = 5.0


def create_app(
    settings: Settings | None = None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    telemetry_transport: httpx.AsyncBaseTransport | None = None,
    callback_resolver: Resolver = resolve_addresses,
    audit_transport: httpx.AsyncBaseTransport | None = None,
    audit_resolver: Resolver = resolve_addresses,
    audit_policy: AuditPolicy | None = None,
) -> FastAPI:
    settings = settings or Settings()
    identity = Identity.from_seed(settings.agent_seed_phrase.get_secret_value(), 0)
    admission = Admission()
    locales = ConversationLocales()
    audits = AuditService(policy=audit_policy)
    inspector = MeasurementRunner(
        policy=audit_policy, transport=audit_transport, resolver=audit_resolver
    )
    ingest_key = settings.ms_ingest_key.get_secret_value() if settings.ms_ingest_key else ""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            timeout=5,
            follow_redirects=False,
            trust_env=False,
            transport=transport,
            limits=httpx.Limits(max_connections=4, max_keepalive_connections=4),
        ) as client:
            app.state.delivery = AgentverseDelivery(
                client, resolver=callback_resolver, callback_transport=transport
            )
            chat_audits = ChatAudits(identity, audits, admission, app.state.delivery)
            app.state.chat_audits = chat_audits
            async with httpx.AsyncClient(
                timeout=3,
                follow_redirects=False,
                trust_env=False,
                transport=telemetry_transport,
                limits=httpx.Limits(max_connections=1, max_keepalive_connections=1),
            ) as telemetry_client:
                tracker = ShipmasTracker(ingest_key, telemetry_client)
                app.state.shipmas = tracker
                worker = asyncio.create_task(tracker.run()) if tracker.enabled else None
                audits.start(inspector.inspect)
                app.state.agent_ready = True
                try:
                    yield
                finally:
                    app.state.agent_ready = False
                    await chat_audits.stop()
                    await audits.stop()
                    if worker is not None:
                        worker.cancel()
                        with suppress(asyncio.CancelledError):
                            await worker

    app = FastAPI(title="ShipPulse", version="0.1.0", lifespan=lifespan)
    app.add_middleware(ChatDiagnostics)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.web_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Location", "Retry-After"],
        allow_credentials=False,
        max_age=600,
    )
    app.state.agent_ready = False
    app.state.audits = audits

    @app.head("/chat", include_in_schema=False)
    @app.head("/submit", include_in_schema=False)
    async def readiness(request: Request) -> Response:
        address = request.headers.get("x-uagents-address")
        if not request.app.state.agent_ready:
            status = "not-ready"
        elif address is None:
            status = "indeterminate"
        else:
            status = "ready" if address == identity.address else "not-ready"
        headers = {"x-uagents-status": status}
        if status == "ready":
            headers["x-uagents-response-time-hint"] = "15"
        return Response(status_code=200, headers=headers)

    @app.get("/health")
    @app.get("/status", include_in_schema=False)
    async def health() -> dict[str, str | bool]:
        return {
            "status": "ok",
            "stage": "chat-audits",
            "agent_address": identity.address,
            "audits_enabled": audits.running,
            "ai_enabled": False,
            "scoring_version": SCORING_VERSION,
            "progress_enabled": True,
            "shipmas_tracking_enabled": bool(ingest_key.strip()),
        }

    @app.post(
        "/audits",
        status_code=202,
        response_model=AuditJob,
        responses={
            status: {"model": AuditErrorResponse} for status in (408, 413, 415, 422, 429, 503)
        },
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {"application/json": {"schema": AuditRequest.model_json_schema()}},
            }
        },
    )
    async def create_audit(request: Request, response: Response) -> AuditJob:
        if (
            request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            != "application/json"
        ):
            raise HTTPException(415, audit_error("invalid_request", "en").model_dump())
        body = bytearray()
        try:
            async with asyncio.timeout(AUDIT_INPUT_TIMEOUT):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > 4096:
                        raise HTTPException(413, audit_error("invalid_request", "en").model_dump())
                    body.extend(chunk)
        except TimeoutError as error:
            raise HTTPException(408, audit_error("invalid_request", "en").model_dump()) from error
        try:
            payload = AuditRequest.model_validate_json(body)
        except ValidationError as error:
            raise HTTPException(422, audit_error("invalid_request", "en").model_dump()) from error
        if not audits.running:
            raise HTTPException(503, audit_error("busy", payload.locale).model_dump())
        # Forwarded headers are attacker-controlled unless a trusted proxy is
        # explicitly configured. The socket peer is conservative behind Render.
        client = "http:" + (request.client.host if request.client else "unknown")
        try:
            job = audits.submit(payload.url, payload.locale, client)
        except AuditRejected as error:
            headers = {"Retry-After": str(error.retry_after)} if error.retry_after else None
            raise HTTPException(
                error.status_code,
                audit_error(error.code, payload.locale).model_dump(),
                headers=headers,
            ) from error
        response.headers["Location"] = f"/audits/{job.id}"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Retry-After"] = "1"
        return job

    @app.get(
        "/audits/{job_id}", response_model=AuditJob, responses={404: {"model": AuditErrorResponse}}
    )
    async def get_audit(job_id: str, response: Response, locale: Locale = "en") -> AuditJob:
        try:
            job = audits.get(UUID(job_id))
        except ValueError:
            job = None
        if job is None:
            raise HTTPException(404, audit_error("not_found", locale).model_dump())
        response.headers["Cache-Control"] = "no-store"
        if job.status in ("completed", "failed"):
            response.headers["Retry-After"] = str(audits.retry_after(job))
        return job

    @app.post("/chat")
    @app.post("/submit", include_in_schema=False)
    async def chat(request: Request) -> dict[str, str]:
        request.state.chat_stage = "body"
        try:
            async with asyncio.timeout(5):
                body = bytearray()
                async for chunk in request.stream():
                    body.extend(chunk)
                    if len(body) > MAX_BODY_BYTES:
                        raise HTTPException(413, "message_too_large")
        except TimeoutError as error:
            raise HTTPException(408, "request_timeout") from error
        request.state.chat_stage = "envelope"
        try:
            envelope = Envelope.model_validate_json(body)
        except (ValidationError, LegacyValidationError) as error:
            raise HTTPException(422, "invalid_envelope") from error
        if envelope.version != 1 or envelope.target != identity.address:
            raise HTTPException(400, "invalid_target_or_version")
        request.state.chat_sender_kind = "user" if envelope.sender.startswith("user") else "agent"
        request.state.chat_signed = "true" if envelope.signature else "false"
        request.state.chat_stage = "signature"
        try:
            verified = envelope.verify()
        except Exception:
            # Malformed addresses and encodings must fail closed at this crypto boundary.
            verified = False
        if not verified:
            raise HTTPException(401, "invalid_signature")
        if envelope.expires is not None and envelope.expires < int(time.time()):
            raise HTTPException(400, "expired_envelope")
        request.state.chat_stage = "message"
        try:
            if envelope.schema_digest == Model.build_schema_digest(ChatAcknowledgement):
                ChatAcknowledgement.model_validate_json(envelope.decode_payload())
                request.state.chat_stage = "acknowledged"
                return {"status": "acknowledged"}
            if envelope.schema_digest != Model.build_schema_digest(ChatMessage):
                raise HTTPException(400, "unsupported_schema")
            message = ChatMessage.model_validate_json(envelope.decode_payload())
        except (ValueError, UnicodeError) as error:
            raise HTTPException(422, "invalid_message") from error
        text = " ".join(c.text for c in message.content if isinstance(c, TextContent))
        if not text.strip() or len(text) > 4000:
            raise HTTPException(422, "text_required_or_too_long")
        key = f"{envelope.sender}:{envelope.session}:{message.msg_id}"
        request.state.chat_stage = "admission"
        if not admission.enter(envelope.sender, key):
            request.state.chat_stage = "duplicate"
            return {"status": "duplicate"}
        success = False
        deferred = False
        request.state.chat_stage = "delivery"
        try:
            locale = locales.choose(envelope.sender, envelope.session, text)
            url, prompt = audit_input(text, locale)
            async with asyncio.timeout(15):
                await request.app.state.delivery.send(
                    responses(
                        identity,
                        envelope,
                        message,
                        text=prompt if prompt else PROGRESS[locale],
                        terminal=url is None,
                    )
                )
            if url is not None:
                request.app.state.chat_audits.launch(envelope, url, locale, key)
                deferred = True
            success = True
            request.app.state.shipmas.record(envelope.sender)
        except (DeliveryError, TimeoutError) as error:
            if isinstance(error, DeliveryError):
                request.state.chat_reason = error.reason
                request.state.chat_delivery_phase = error.phase
                request.state.chat_upstream_status = error.status_code or "none"
            else:
                request.state.chat_reason = "delivery_timeout"
            raise HTTPException(502, "agent_delivery_unavailable") from error
        finally:
            if not deferred:
                admission.leave(key, success)
        request.state.chat_stage = "accepted"
        return {"status": "accepted"}

    return app
