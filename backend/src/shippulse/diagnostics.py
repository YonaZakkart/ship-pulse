"""Log fixed chat metadata; never log bodies, identities, URLs, or remote error text."""

import logging
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("shippulse.chat")


class ChatDiagnostics:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        # Uvicorn does not configure application loggers. Keep HTTPX and other
        # libraries at their existing levels; they may include credentialed URLs.
        if not logger.hasHandlers():
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
            logger.addHandler(handler)
        logger.setLevel(logging.INFO)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["path"] not in ("/chat", "/submit")
            or scope["method"] not in ("HEAD", "POST")
        ):
            await self.app(scope, receive, send)
            return

        state = scope.setdefault("state", {})
        started = time.monotonic()
        status = 500
        mode = "async"
        for name, value in scope.get("headers", []):
            if name.lower() == b"x-uagents-connection" and value == b"sync":
                mode = "sync"
                break

        async def capture_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture_status)
        finally:
            logger.info(
                "agent_chat method=%s path=%s http_status=%d mode=%s stage=%s "
                "sender_kind=%s signed=%s delivery_phase=%s upstream_status=%s "
                "reason=%s duration_ms=%d",
                scope["method"],
                scope["path"],
                status,
                mode,
                state.get("chat_stage", "readiness" if scope["method"] == "HEAD" else "body"),
                state.get("chat_sender_kind", "unknown"),
                state.get("chat_signed", "unknown"),
                state.get("chat_delivery_phase", "none"),
                state.get("chat_upstream_status", "none"),
                state.get("chat_reason", "none"),
                round((time.monotonic() - started) * 1000),
            )
