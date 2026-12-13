"""Bilingual audit input and ACP messages signed with a stable identity."""

import re
import time
from uuid import UUID

from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
)
from uagents_core.envelope import Envelope
from uagents_core.identity import Identity
from uagents_core.models import Model

from shippulse.audits import AuditJob, Locale, audit_error
from shippulse.callbacks import CallbackError, callback_url

URL_PROMPTS = {
    "en": "Send one public HTTPS URL to audit. Use en: or es: to choose the report language.",
    "es": "Envía una URL HTTPS pública para auditar. Usa en: o es: para elegir el idioma.",
}
PROGRESS = {
    "en": "URL received. Checking safety and audit availability; I will send the result here.",
    "es": "URL recibida. Comprobando seguridad y disponibilidad; enviaré el resultado aquí.",
}
URL_PATTERN = re.compile(r"https?://[^\s<>`\"']+", re.IGNORECASE)


class ConversationLocales:
    """Keep only a bounded, temporary language preference per sender/session."""

    def __init__(self) -> None:
        self._values: dict[tuple[str, UUID], tuple[float, Locale]] = {}

    def choose(self, sender: str, session: UUID, text: str) -> Locale:
        now = time.monotonic()
        self._values = {k: v for k, v in self._values.items() if v[0] > now}
        text = URL_PATTERN.sub("", text).casefold().strip()
        key = (sender, session)
        locale: Locale = self._values.get(key, (0, "en"))[1]
        if re.match(r"en\s*:", text):
            locale = "en"
        elif re.match(r"es\s*:", text):
            locale = "es"
        elif re.search(r"\b(english|inglés|ingles)\b", text):
            locale = "en"
        elif re.search(
            r"\b(hola|español|espanol|spanish|audita|auditar|auditoría|auditoria|revisa|analiza|"
            r"gracias|comprueba|verifica)\b",
            text,
        ):
            locale = "es"
        if key not in self._values and len(self._values) >= 1024:
            self._values.pop(next(iter(self._values)))
        self._values[key] = (now + 900, locale)
        return locale


def audit_input(text: str, locale: Locale) -> tuple[str | None, str | None]:
    urls = set()
    for match in URL_PATTERN.finditer(text):
        url = match.group().rstrip(".,;!?")
        # Remove Markdown/prose closing punctuation, preserving balanced URL paths.
        for opening, closing in (("(", ")"), ("[", "]"), ("{", "}")):
            while url.endswith(closing) and url.count(closing) > url.count(opening):
                url = url[:-1]
        urls.add(url)
    if not urls:
        return None, URL_PROMPTS[locale]
    if len(urls) != 1:
        return None, (
            "Envía una sola URL HTTPS pública por mensaje."
            if locale == "es"
            else "Send only one public HTTPS URL per message."
        )
    url = urls.pop()
    try:
        callback_url(url)
    except CallbackError:
        return None, audit_error("invalid_url", locale).message
    return url, None


def report_text(job: AuditJob) -> str:
    """Render only validated measurements and static advice, never remote bodies."""
    spanish = job.locale == "es"
    if job.error:
        return f"{job.error.message} ({job.error.code})"
    result = job.result
    if result is None or result.measurements is None or result.diagnosis is None:
        return audit_error("internal_error", job.locale).message
    metrics, diagnosis = result.measurements, result.diagnosis
    labels = (
        ("Auditoría ShipPulse", "Puntuación", "Muestras", "Errores", "Evidencia")
        if spanish
        else ("ShipPulse audit", "Score", "Samples", "Errors", "Evidence")
    )
    grade: str | None = diagnosis.grade
    if spanish and grade:
        grade = {
            "Production Ready": "Lista para producción",
            "Needs Caching": "Necesita caché",
            "Bottleneck Detected": "Cuello de botella detectado",
            "Critical": "Crítico",
            "Review Recommended": "Conviene revisar la configuración",
        }[grade]
    unknown = "No medido" if spanish else "Not measured"

    def latency(value: float | None) -> str:
        return unknown if value is None else f"{value:.1f} ms"

    status = ", ".join(f"{code}: {count}" for code, count in sorted(metrics.status_counts.items()))
    tls = (
        ("verificado" if spanish else "verified")
        if result.tls.verified is True
        else ("no válido" if spanish else "invalid")
        if result.tls.verified is False
        else unknown
    )
    expiry = result.tls.expires_at.isoformat() if result.tls.expires_at else unknown
    provisional = " (provisional)" if diagnosis.provisional else ""
    errors = unknown if metrics.error_rate is None else f"{100 * metrics.error_rate:.1f}%"
    lines = [
        labels[0],
        f"Audit ID: {job.id}",
        f"{labels[1]}: {diagnosis.score}/100{provisional}" + (f" — {grade}" if grade else ""),
        f"{labels[2]}: {metrics.samples_collected}/{metrics.requested_samples}",
        f"p50: {latency(metrics.p50_ms)} | p95: {latency(metrics.p95_ms)} | "
        f"max: {latency(metrics.max_ms)}",
        f"{labels[3]}: {errors} | HTTP: {status or unknown}",
        f"TLS: {tls} | {'Caducidad' if spanish else 'Expiry'}: {expiry}",
    ]
    if diagnosis.summary:
        lines.extend(
            [diagnosis.summary.checked, diagnosis.summary.assessment, diagnosis.summary.caveat]
        )
    if metrics.partial:
        lines.append(
            "Muestra parcial; no demuestra capacidad bajo carga."
            if spanish
            else "Partial sample; this does not demonstrate load capacity."
        )
    for index, finding in enumerate(diagnosis.findings, 1):
        evidence = ", ".join(f"{item.metric}={item.value:g}" for item in finding.evidence)
        lines.extend(
            [
                "",
                f"{index}. {finding.title}",
                finding.explanation,
                f"{labels[4]}: {evidence}",
                f"```{finding.snippet.language}\n{finding.snippet.code}\n```",
                finding.snippet.scope,
            ]
        )
    return "\n".join(lines)


def signed_envelope(
    identity: Identity, destination: str, session: UUID, message: Model
) -> Envelope:
    envelope = Envelope(
        version=1,
        sender=identity.address,
        target=destination,
        session=session,
        schema_digest=Model.build_schema_digest(message),
    )
    envelope.encode_payload(message.model_dump_json())
    envelope.sign(identity)
    return envelope


def reply_envelope(
    identity: Identity, incoming: Envelope, text: str, *, terminal: bool = True
) -> Envelope:
    reply = ChatMessage(content=[TextContent(type="text", text=text)])
    if terminal:
        reply.content.append(EndSessionContent(type="end-session"))
    return signed_envelope(identity, incoming.sender, incoming.session, reply)


def responses(
    identity: Identity,
    incoming: Envelope,
    message: ChatMessage,
    *,
    text: str | None = None,
    terminal: bool = True,
) -> list[Envelope]:
    if text is None:
        incoming_text = " ".join(c.text for c in message.content if isinstance(c, TextContent))
        locale = ConversationLocales().choose(incoming.sender, incoming.session, incoming_text)
        text = URL_PROMPTS[locale]
    acknowledgement = ChatAcknowledgement(acknowledged_msg_id=message.msg_id)
    return [
        signed_envelope(identity, incoming.sender, incoming.session, acknowledgement),
        reply_envelope(identity, incoming, text, terminal=terminal),
    ]
