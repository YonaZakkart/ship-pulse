"""Bounded audit continuations; webhook delivery and audit execution are independent."""

import asyncio
import logging

from uagents_core.envelope import Envelope
from uagents_core.identity import Identity

from shippulse.admission import Admission
from shippulse.agent import reply_envelope, report_text
from shippulse.audits import AuditJob, AuditRejected, AuditService, Locale, audit_error
from shippulse.delivery import AgentverseDelivery, DeliveryError

logger = logging.getLogger("shippulse.chat")


class ChatAudits:
    def __init__(
        self,
        identity: Identity,
        audits: AuditService,
        admission: Admission,
        delivery: AgentverseDelivery,
    ) -> None:
        self.identity = identity
        self.audits = audits
        self.admission = admission
        self.delivery = delivery
        self._tasks: set[asyncio.Task[None]] = set()

    def launch(self, envelope: Envelope, url: str, locale: Locale, key: str) -> None:
        # Reserve through the web's exact service before returning HTTP 200.
        # A failed final delivery must never cause retries to create another audit.
        job = None
        error_text = ""
        try:
            job = self.audits.submit(url, locale, "agent:" + envelope.sender)
        except AuditRejected as error:
            error_text = audit_error(error.code, locale).message + f" ({error.code})"
            if error.retry_after:
                error_text += (
                    f" Reintenta en {error.retry_after} s."
                    if locale == "es"
                    else f" Retry in {error.retry_after} s."
                )
        task = asyncio.create_task(self._finish(envelope, job, locale, key, error_text))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _finish(
        self, envelope: Envelope, job: AuditJob | None, locale: Locale, key: str, text: str
    ) -> None:
        try:
            if job is not None:
                async with asyncio.timeout(self.audits.policy.deadline + 1):
                    completed = await self.audits.wait(job.id)
                text = (
                    report_text(completed)
                    if completed is not None
                    else audit_error("not_found", locale).message
                )
            async with asyncio.timeout(15):
                await self.delivery.send([reply_envelope(self.identity, envelope, text)])
            logger.info("agent_audit stage=delivered reason=none")
        except (DeliveryError, TimeoutError) as error:
            reason = error.reason if isinstance(error, DeliveryError) else "delivery_timeout"
            phase = error.phase if isinstance(error, DeliveryError) else "reply"
            status = error.status_code if isinstance(error, DeliveryError) else None
            logger.warning(
                "agent_audit stage=delivery_failed delivery_phase=%s upstream_status=%s reason=%s",
                phase,
                status or "none",
                reason,
            )
        except asyncio.CancelledError:
            logger.info("agent_audit stage=cancelled reason=service_shutdown")
            raise
        except Exception:
            # Neither remote text nor conversation identifiers belong in logs.
            logger.error("agent_audit stage=failed reason=internal_error")
        finally:
            self.admission.leave(key, True)

    async def stop(self) -> None:
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
