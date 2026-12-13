"""Bounded in-memory audit jobs and admission shared by HTTP and agent callers."""

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from typing import Literal, Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from shippulse.callbacks import CallbackError, callback_url
from shippulse.reports import Diagnosis, Measurements, TLSInfo, diagnose

type Locale = Literal["en", "es"]
type ErrorCode = Literal[
    "invalid_request",
    "invalid_url",
    "non_public_target",
    "dns_unavailable",
    "domain_cooldown",
    "rate_limited",
    "busy",
    "http_error",
    "deadline_exceeded",
    "response_too_large",
    "redirect_limit",
    "redirect_loop",
    "invalid_redirect",
    "request_budget_exhausted",
    "service_shutdown",
    "internal_error",
    "not_found",
]

MESSAGES = {
    "invalid_request": ("Check the URL and language fields.", "Revisa la URL y el idioma."),
    "invalid_url": (
        "Use a public HTTPS domain without credentials.",
        "Usa un dominio HTTPS público sin credenciales.",
    ),
    "non_public_target": (
        "The target must resolve only to public addresses.",
        "El destino debe resolver solo a direcciones públicas.",
    ),
    "dns_unavailable": (
        "The target domain could not be resolved.",
        "No se pudo resolver el dominio del destino.",
    ),
    "domain_cooldown": (
        "Wait before checking this domain again.",
        "Espera antes de volver a revisar este dominio.",
    ),
    "rate_limited": (
        "Too many inspections. Try again later.",
        "Demasiadas inspecciones. Inténtalo más tarde.",
    ),
    "busy": (
        "The service is busy. Try again later.",
        "El servicio está ocupado. Inténtalo más tarde.",
    ),
    "http_error": ("The target could not be reached.", "No se pudo conectar con el destino."),
    "deadline_exceeded": (
        "The inspection exceeded its time limit.",
        "La inspección superó el tiempo límite.",
    ),
    "response_too_large": (
        "The target response exceeded the byte limit.",
        "La respuesta del destino superó el límite de bytes.",
    ),
    "redirect_limit": (
        "The target exceeded the redirect limit.",
        "El destino superó el límite de redirecciones.",
    ),
    "redirect_loop": (
        "The target has a redirect loop.",
        "El destino tiene un bucle de redirecciones.",
    ),
    "invalid_redirect": (
        "The redirect target is not allowed.",
        "El destino de la redirección no está permitido.",
    ),
    "request_budget_exhausted": (
        "The request budget was exhausted.",
        "Se agotó el presupuesto de peticiones.",
    ),
    "service_shutdown": (
        "The service stopped before completion.",
        "El servicio se detuvo antes de terminar.",
    ),
    "internal_error": (
        "The inspection could not be completed.",
        "No se pudo completar la inspección.",
    ),
    "not_found": (
        "This inspection was not found or has expired.",
        "No se encontró esta inspección o ya caducó.",
    ),
}


class AuditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=1, max_length=2048)
    locale: Locale = "en"


class AuditError(BaseModel):
    model_config = ConfigDict(frozen=True)
    code: ErrorCode
    message: str


class AuditErrorResponse(BaseModel):
    detail: AuditError


def audit_error(code: ErrorCode, locale: Locale) -> AuditError:
    return AuditError(code=code, message=MESSAGES[code][locale == "es"])


def public_url(url: str) -> str:
    """Queries are needed only by the running request, never by stored reports."""
    return str(callback_url(url).copy_with(query=None))


class Observation(BaseModel):
    model_config = ConfigDict(frozen=True)
    url: str
    status_code: int
    http_version: str
    elapsed_ms: float
    response_bytes_raw: int
    headers: dict[str, str]
    tls: TLSInfo = Field(default_factory=TLSInfo)
    body_limited: bool = False


class InspectionResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    kind: Literal["inspection", "audit"] = "inspection"
    final_url: str
    requests_used: int
    observations: list[Observation]
    measurements: Measurements | None = None
    tls: TLSInfo = Field(default_factory=TLSInfo)
    diagnosis: Diagnosis | None = None
    final_headers: dict[str, str] = Field(default_factory=dict)


class AuditProgress(BaseModel):
    model_config = ConfigDict(frozen=True)
    samples_completed: int = Field(default=0, ge=0, le=20)
    samples_target: int = Field(default=10, ge=1, le=20)
    requests_used: int = Field(default=0, ge=0, le=20)
    request_limit: int = Field(default=20, ge=1, le=20)


class AuditJob(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: UUID
    url: str
    locale: Locale
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    stage: Literal["validating", "inspecting", "measuring", "diagnosing"] = "validating"
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: InspectionResult | None = None
    error: AuditError | None = None
    progress: AuditProgress = Field(default_factory=AuditProgress)


@dataclass(frozen=True)
class AuditPolicy:
    max_pending: int = 4
    max_records: int = 128
    ttl: float = 900
    cooldown: int = 300
    window: int = 300
    client_limit: int = 3
    global_limit: int = 20
    max_tracking: int = 1024
    deadline: float = 25
    max_requests: int = 20
    max_redirects: int = 3
    byte_limit: int = 1_048_576
    target_samples: int = 10


class AuditFailure(Exception):
    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code)
        self.code = code


class AuditRejected(AuditFailure):
    def __init__(self, code: ErrorCode, retry_after: int = 60, status_code: int = 429) -> None:
        super().__init__(code)
        self.retry_after = retry_after
        self.status_code = status_code


type Stage = Literal["validating", "inspecting", "measuring", "diagnosing"]


class ProgressReporter(Protocol):
    def __call__(
        self,
        stage: Stage,
        *,
        samples_completed: int | None = None,
        requests_used: int | None = None,
    ) -> None: ...


class Inspector(Protocol):
    def __call__(
        self,
        url: str,
        claim_domain: Callable[[str], None],
        *,
        time_budget: float | None = None,
        progress: ProgressReporter | None = None,
    ) -> Awaitable[InspectionResult]: ...


class AuditService:
    def __init__(
        self, *, policy: AuditPolicy | None = None, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.policy = policy or AuditPolicy()
        self.clock = clock
        self._jobs: dict[UUID, AuditJob] = {}
        self._expires: dict[UUID, float] = {}
        self._created: dict[UUID, float] = {}
        self._completed: dict[UUID, asyncio.Event] = {}
        self._domains: dict[str, tuple[float, UUID]] = {}
        self._clients: dict[str, tuple[float, int]] = {}
        self._global: tuple[float, int] = (0, 0)
        self._pending = 0
        self._queue: asyncio.Queue[tuple[UUID, str]] = asyncio.Queue(self.policy.max_pending)
        self._worker: asyncio.Task[None] | None = None

    @property
    def running(self) -> bool:
        return self._worker is not None and not self._worker.done()

    def start(self, inspector: Inspector) -> None:
        if self.running:
            raise RuntimeError("audit_worker_already_started")
        self._worker = asyncio.create_task(self._run(inspector))

    async def stop(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            with suppress(asyncio.CancelledError):
                await self._worker
            self._worker = None
        while not self._queue.empty():
            job_id, _ = self._queue.get_nowait()
            self.fail(job_id, "service_shutdown")
            self._queue.task_done()

    async def wait_idle(self) -> None:
        await self._queue.join()

    async def wait(self, job_id: UUID) -> AuditJob | None:
        """Await this job only, without polling or blocking other callers."""
        event = self._completed.get(job_id)
        if event is None:
            return None
        await event.wait()
        return self.get(job_id)

    async def _run(self, inspector: Inspector) -> None:
        while True:
            try:
                job_id, url = await asyncio.wait_for(self._queue.get(), 30)
            except TimeoutError:
                self.cleanup()
                continue
            try:
                job = self._jobs.get(job_id)
                if job is None or job.status in ("completed", "failed"):
                    continue
                self._jobs[job_id] = job.model_copy(
                    update={
                        "status": "running",
                        "stage": "validating",
                        "started_at": datetime.now(UTC),
                    }
                )
                remaining = self.policy.deadline - (self.clock() - self._created[job_id])
                if remaining <= 0:
                    raise TimeoutError
                async with asyncio.timeout(remaining):
                    result = await inspector(
                        url,
                        partial(self.claim_domain, job_id),
                        time_budget=remaining,
                        progress=partial(self._progress, job_id),
                    )
                    if result.measurements is not None:
                        self._progress(job_id, "diagnosing")
                        result = result.model_copy(
                            update={
                                "diagnosis": diagnose(
                                    result.measurements,
                                    result.tls,
                                    result.final_headers,
                                    job.locale,
                                )
                            }
                        )
                    self._finish(job_id, result=result)
            except TimeoutError:
                self.fail(job_id, "deadline_exceeded")
            except asyncio.CancelledError:
                self.fail(job_id, "service_shutdown")
                raise
            except AuditFailure as error:
                self.fail(job_id, error.code)
            except Exception:
                # Never log exception text: network errors may contain private
                # URLs. Keep the worker alive and make the failure terminal.
                self.fail(job_id, "internal_error")
            finally:
                self._queue.task_done()

    def _progress(
        self,
        job_id: UUID,
        stage: Stage,
        *,
        samples_completed: int | None = None,
        requests_used: int | None = None,
    ) -> None:
        job = self._jobs.get(job_id)
        if job and job.status == "running":
            current = job.progress
            snapshot = AuditProgress(
                samples_completed=current.samples_completed
                if samples_completed is None
                else samples_completed,
                samples_target=current.samples_target,
                requests_used=current.requests_used if requests_used is None else requests_used,
                request_limit=current.request_limit,
            )
            self._jobs[job_id] = job.model_copy(update={"stage": stage, "progress": snapshot})

    def cleanup(self) -> None:
        now = self.clock()
        for job_id, expiry in list(self._expires.items()):
            if expiry <= now:
                self._jobs.pop(job_id, None)
                self._created.pop(job_id, None)
                self._completed.pop(job_id, None)
                self._expires.pop(job_id)
        self._domains = {k: v for k, v in self._domains.items() if v[0] > now}
        self._clients = {k: v for k, v in self._clients.items() if v[0] > now}

    def get(self, job_id: UUID) -> AuditJob | None:
        self.cleanup()
        job = self._jobs.get(job_id)
        return job.model_copy(deep=True) if job else None

    def retry_after(self, job: AuditJob) -> int:
        """Report the initial domain's actual remaining cooldown without extending it."""
        hostname = callback_url(job.url).raw_host.decode("ascii")
        reserved = self._domains.get(hostname)
        if reserved is None:
            return 0
        return max(0, math.ceil(reserved[0] - self.clock()))

    def claim_domain(self, job_id: UUID, hostname: str) -> None:
        self.cleanup()
        now = self.clock()
        previous = self._domains.get(hostname)
        if previous and previous[1] != job_id:
            raise AuditRejected("domain_cooldown", math.ceil(previous[0] - now))
        if not previous:
            if len(self._domains) >= self.policy.max_tracking:
                raise AuditRejected("busy")
            self._domains[hostname] = (now + self.policy.cooldown, job_id)

    def submit(self, url: str, locale: Locale, client: str) -> AuditJob:
        try:
            parsed = callback_url(url)
        except CallbackError as error:
            raise AuditRejected("invalid_url", 0, 422) from error
        self.cleanup()
        now = self.clock()
        if (
            self._pending >= self.policy.max_pending
            or self._queue.full()
            or len(self._jobs) >= self.policy.max_records
        ):
            raise AuditRejected("busy")
        if client not in self._clients and len(self._clients) >= self.policy.max_tracking:
            raise AuditRejected("busy")
        client_expiry, count = self._clients.get(client, (now + self.policy.window, 0))
        global_expiry, global_count = self._global
        if global_expiry <= now:
            global_expiry, global_count = now + self.policy.window, 0
        if count >= self.policy.client_limit or global_count >= self.policy.global_limit:
            raise AuditRejected("rate_limited", self.policy.window)
        job = AuditJob(
            id=uuid4(),
            url=public_url(str(parsed)),
            locale=locale,
            created_at=datetime.now(UTC),
            progress=AuditProgress(
                samples_target=self.policy.target_samples, request_limit=self.policy.max_requests
            ),
        )
        self.claim_domain(job.id, parsed.raw_host.decode("ascii"))
        self._clients[client] = (client_expiry, count + 1)
        self._global = (global_expiry, global_count + 1)
        self._jobs[job.id] = job
        self._created[job.id] = now
        self._completed[job.id] = asyncio.Event()
        self._pending += 1
        self._queue.put_nowait((job.id, str(parsed)))
        return job

    def fail(self, job_id: UUID, code: ErrorCode) -> None:
        job = self._jobs.get(job_id)
        if job is not None:
            self._finish(job_id, error=audit_error(code, job.locale))

    def _finish(
        self,
        job_id: UUID,
        *,
        error: AuditError | None = None,
        result: InspectionResult | None = None,
    ) -> None:
        job = self._jobs[job_id]
        if job.status in ("completed", "failed"):
            return
        self._jobs[job_id] = job.model_copy(
            update={
                "status": "failed" if error else "completed",
                "finished_at": datetime.now(UTC),
                "error": error,
                "result": result,
            }
        )
        self._expires[job_id] = self.clock() + self.policy.ttl
        self._pending -= 1
        self._completed[job_id].set()
