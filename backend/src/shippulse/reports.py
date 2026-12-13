"""Deterministic measurements and bilingual advice derived only from observed data."""

import math
import re
from collections import Counter
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from shippulse.explanations import PlainAdvice, PlainSummary, plain_advice

SCORING_VERSION = "shippulse-3"
type Grade = Literal[
    "Production Ready", "Needs Caching", "Bottleneck Detected", "Critical", "Review Recommended"
]


class TLSInfo(BaseModel):
    model_config = ConfigDict(frozen=True)
    verified: bool | None = None
    expires_at: datetime | None = None
    days_remaining: float | None = None


class Sample(BaseModel):
    model_config = ConfigDict(frozen=True)
    elapsed_ms: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    status_code: int | None = Field(default=None, ge=100, le=599)
    error: Literal["transport"] | None = None
    body_limited: bool = False


class Measurements(BaseModel):
    model_config = ConfigDict(frozen=True)
    requested_samples: int
    samples_collected: int
    successful_samples: int
    transport_errors: int
    http_errors: int
    error_rate: float | None
    http_requests: int
    status_counts: dict[str, int]
    p50_ms: float | None
    p95_ms: float | None
    max_ms: float | None
    percentile_method: Literal["nearest-rank"] = "nearest-rank"
    connection_policy: Literal["fresh-connection-dns-and-redirects-included"] = (
        "fresh-connection-dns-and-redirects-included"
    )
    partial: bool
    stop_reason: Literal["complete", "deadline", "request_budget"]
    aborted_samples: int = 0
    body_limited_samples: int = 0


class Evidence(BaseModel):
    metric: str
    value: float = Field(allow_inf_nan=False)


class Snippet(BaseModel):
    language: Literal["bash", "http", "json"]
    code: str
    scope: str


class Finding(BaseModel):
    code: str
    kind: Literal["fix", "maintenance"]
    title: str
    explanation: str
    evidence: list[Evidence] = Field(min_length=1, max_length=4)
    snippet: Snippet
    priority: Literal["high", "medium", "low"] = "low"
    simple: PlainAdvice | None = None


class Diagnosis(BaseModel):
    scoring_version: str = SCORING_VERSION
    mode: Literal["deterministic"] = "deterministic"
    score: int = Field(ge=0, le=100)
    grade: Grade | None
    provisional: bool
    findings: list[Finding] = Field(min_length=3, max_length=3)
    summary: PlainSummary | None = None


def summarize(
    samples: list[Sample],
    *,
    target: int,
    requests_used: int,
    statuses: list[int],
    stop_reason: Literal["complete", "deadline", "request_budget"] = "complete",
    aborted_samples: int = 0,
) -> Measurements:
    values = sorted(s.elapsed_ms for s in samples if s.elapsed_ms is not None)
    transport = sum(s.error is not None for s in samples)
    http_errors = sum(s.status_code is not None and s.status_code >= 400 for s in samples)
    successful = sum(s.status_code is not None and 200 <= s.status_code < 400 for s in samples)
    return Measurements(
        requested_samples=target,
        samples_collected=len(samples),
        successful_samples=successful,
        transport_errors=transport,
        http_errors=http_errors,
        error_rate=(transport + http_errors) / len(samples) if samples else None,
        http_requests=requests_used,
        status_counts=dict(Counter(str(s) for s in statuses)),
        p50_ms=values[math.ceil(len(values) * 0.5) - 1] if values else None,
        p95_ms=values[math.ceil(len(values) * 0.95) - 1] if values else None,
        max_ms=values[-1] if values else None,
        partial=len(samples) < target or stop_reason != "complete",
        stop_reason=stop_reason,
        aborted_samples=aborted_samples,
        body_limited_samples=sum(sample.body_limited for sample in samples),
    )


# Descriptions concern this sample/response, never a site's entire configuration.
TEXT = {
    "availability": (
        "Investigate failed requests",
        "Investiga las peticiones fallidas",
        "HTTP or transport failures were observed. Check application and dependency logs.",
        "Se observaron fallos HTTP o de transporte. "
        "Revisa los logs de la aplicación y sus dependencias.",
    ),
    "latency": (
        "Review response latency",
        "Revisa la latencia de respuesta",
        "The measured p95 is elevated. Trace server work and review caching of public assets.",
        "El p95 medido es elevado. Revisa el trabajo del servidor y la caché de recursos públicos.",
    ),
    "tls_invalid": (
        "Review HTTPS validation",
        "Revisa la validación HTTPS",
        "Verified HTTPS could not be established from the available TLS evidence.",
        "La evidencia TLS disponible no confirma una conexión HTTPS verificada.",
    ),
    "tls_expiry": (
        "Review certificate renewal",
        "Revisa la renovación del certificado",
        "The observed certificate is near expiry. Verify automatic renewal with your host.",
        "El certificado observado está cerca de caducar. "
        "Comprueba la renovación automática del alojamiento.",
    ),
    "tls_metadata": (
        "Verify certificate metadata",
        "Comprueba los datos del certificado",
        "Certificate metadata is incomplete; this is not evidence of an invalid certificate.",
        "Los datos del certificado están incompletos; "
        "esto no demuestra que el certificado sea inválido.",
    ),
    "hsts": (
        "Review the HSTS response header",
        "Revisa la cabecera HSTS",
        "An enabled HSTS policy was not observed on the final response. "
        "Configure it on HTTPS responses.",
        "No se observó una política HSTS activa en la respuesta final. "
        "Configúrala en las respuestas HTTPS.",
    ),
    "nosniff": (
        "Declare MIME handling",
        "Declara el tratamiento de tipos MIME",
        "The final response did not declare X-Content-Type-Options: nosniff.",
        "La respuesta final no declaró X-Content-Type-Options: nosniff.",
    ),
    "csp": (
        "Review an HTML content policy",
        "Revisa la política de contenido HTML",
        "No enforced CSP was observed on this HTML response. "
        "Start in report-only mode and adapt allowed origins.",
        "No se observó CSP aplicada en esta respuesta HTML. "
        "Empieza en modo de informes y adapta los orígenes permitidos.",
    ),
    "cache": (
        "Declare a cache policy",
        "Declara una política de caché",
        "Cache-Control was absent on the final response. "
        "Choose a policy appropriate for this content.",
        "No se observó Cache-Control en la respuesta final. "
        "Elige una política adecuada para este contenido.",
    ),
    "coverage": (
        "Complete a small sample later",
        "Completa una muestra pequeña más tarde",
        "The request or time budget limited coverage. "
        "Repeat after the domain cooldown; do not increase traffic.",
        "El presupuesto de peticiones o tiempo limitó la muestra. "
        "Repite tras la espera del dominio sin aumentar el tráfico.",
    ),
    "baseline": (
        "Keep a latency baseline",
        "Conserva una referencia de latencia",
        "Keep these observed timings as a small baseline. They are not a capacity or load test.",
        "Conserva estos tiempos como referencia pequeña. "
        "No son una prueba de capacidad ni de carga.",
    ),
    "cache_maintenance": (
        "Keep cache scope explicit",
        "Mantén explícito el alcance de la caché",
        "Keep personalized responses private. "
        "A present cache header alone does not prove correct caching.",
        "Mantén privadas las respuestas personalizadas. "
        "La presencia de una cabecera no demuestra una caché correcta.",
    ),
    "repeat": (
        "Check again at another time",
        "Revisa de nuevo en otro momento",
        "This is a limited snapshot. "
        "Recheck at a different time while respecting the domain cooldown.",
        "Esta es una observación limitada. "
        "Revisa en otro momento respetando la espera por dominio.",
    ),
}

CURL = "curl --head --max-time 10 https://YOUR_PUBLIC_APP.example/"
CERT = (
    "openssl s_client -connect YOUR_PUBLIC_APP.example:443 "
    "-servername YOUR_PUBLIC_APP.example </dev/null 2>/dev/null "
    "| openssl x509 -noout -dates"
)
SNIPPETS: dict[str, tuple[Literal["bash", "http", "json"], str]] = {
    "tls_invalid": ("bash", CERT),
    "tls_expiry": ("bash", CERT),
    "tls_metadata": ("bash", CERT),
    "hsts": ("http", "Strict-Transport-Security: max-age=31536000"),
    "nosniff": ("http", "X-Content-Type-Options: nosniff"),
    "csp": (
        "http",
        "Content-Security-Policy-Report-Only: default-src 'self'; "
        "object-src 'none'; base-uri 'self'",
    ),
    "cache": ("http", "Cache-Control: private, no-cache"),
    "cache_maintenance": ("http", "Cache-Control: private, no-store"),
}


def diagnose(
    metrics: Measurements, tls: TLSInfo, headers: dict[str, str], locale: Literal["en", "es"]
) -> Diagnosis:
    issues: list[tuple[str, int, list[Evidence]]] = []

    def add(code: str, penalty: int, **evidence: float) -> None:
        issues.append((code, penalty, [Evidence(metric=k, value=v) for k, v in evidence.items()]))

    if metrics.error_rate:
        add(
            "availability",
            math.ceil(metrics.error_rate * 60),
            error_rate=metrics.error_rate,
            error_count=metrics.transport_errors + metrics.http_errors,
            samples=metrics.samples_collected,
        )
    if metrics.p95_ms is not None and metrics.p95_ms >= 500:
        penalty = 25 if metrics.p95_ms >= 2000 else 15 if metrics.p95_ms >= 1000 else 7
        add("latency", penalty, p95_ms=metrics.p95_ms, samples=metrics.samples_collected)
    if tls.verified is False:
        add("tls_invalid", 100, tls_verified=0)
    elif tls.days_remaining is not None and tls.days_remaining < 30:
        add(
            "tls_expiry",
            100 if tls.days_remaining < 0 else 10 if tls.days_remaining < 14 else 5,
            certificate_days_remaining=tls.days_remaining,
        )
    elif tls.verified is not True or tls.expires_at is None:
        add("tls_metadata", 8 if tls.verified is None else 3, tls_metadata_available=0)
    hsts = re.search(
        r'(?:^|;)\s*max-age\s*=\s*"?(\d+)', headers.get("strict-transport-security", ""), re.I
    )
    headers_available = metrics.p95_ms is not None
    if headers_available and (not hsts or int(hsts.group(1)) <= 0):
        add("hsts", 8, hsts_enabled=0)
    if (
        headers_available
        and headers.get("x-content-type-options", "").strip().casefold() != "nosniff"
    ):
        add("nosniff", 4, nosniff_enabled=0)
    if (
        headers_available
        and "text/html" in headers.get("content-type", "").casefold()
        and not headers.get("content-security-policy", "").strip()
    ):
        add("csp", 8, csp_header_present=0)
    cache_present = bool(headers.get("cache-control", "").strip())
    if headers_available and not cache_present:
        add("cache", 5, cache_control_present=0)
    if metrics.partial:
        add(
            "coverage",
            5,
            samples=metrics.samples_collected,
            requested_samples=metrics.requested_samples,
            http_requests=metrics.http_requests,
        )
    score = max(0, 100 - sum(penalty for _, penalty, _ in issues))
    if metrics.p95_ms is None or (metrics.error_rate or 0) >= 1 or tls.verified is False:
        score = 0
    provisional = (
        metrics.partial
        or tls.verified is not True
        or tls.expires_at is None
        or metrics.body_limited_samples > 0
    )
    grade: Grade | None
    if metrics.samples_collected == 0:
        grade = None
    elif score < 40 or (metrics.error_rate or 0) >= 0.5:
        grade = "Critical"
    elif provisional:
        score = min(score, 89)
        grade = None
    elif score < 70 or (metrics.error_rate or 0) > 0 or (metrics.p95_ms or 0) >= 1500:
        grade = "Bottleneck Detected"
    elif not cache_present:
        grade = "Needs Caching"
    elif score < 90 or issues:
        grade = "Review Recommended"
    else:
        grade = "Production Ready"

    # Urgent failures first; penalties rank findings within the same priority.
    def urgency(issue: tuple[str, int, list[Evidence]]) -> int:
        code, penalty, _ = issue
        if code in ("availability", "tls_invalid") or (code == "tls_expiry" and penalty >= 10):
            return 2
        if code in ("latency", "tls_expiry", "hsts", "csp", "coverage", "tls_metadata"):
            return 1
        return 0

    selected = sorted(issues, key=lambda issue: (urgency(issue), issue[1]), reverse=True)[:3]
    fallbacks: list[tuple[str, dict[str, float | int | None]]] = [
        ("baseline", {"p95_ms": metrics.p95_ms, "samples": metrics.samples_collected}),
        ("cache_maintenance", {"cache_control_present": int(cache_present)}),
        ("repeat", {"samples": metrics.samples_collected}),
    ]
    for code, values in fallbacks:
        if len(selected) == 3:
            break
        if code == "cache_maintenance" and not headers_available:
            continue
        selected.append(
            (code, 0, [Evidence(metric=k, value=v) for k, v in values.items() if v is not None])
        )
    findings = []
    spanish = locale == "es"
    for code, penalty, evidence in selected:
        text = TEXT[code]
        language, snippet = SNIPPETS.get(code, ("bash", CURL))
        scope = "Example to review and adapt; never executed by ShipPulse."
        if spanish:
            scope = "Ejemplo para revisar y adaptar; ShipPulse no lo ejecuta."
        if code == "cache":
            scope = (
                "Punto de partida privado para páginas; usa no-store para datos sensibles. "
                "La caché pública prolongada es solo para archivos públicos versionados."
                if spanish
                else "Private starting point for pages; use no-store for sensitive data. "
                "Long-lived public caching is only for versioned public files."
            )
        elif code == "cache_maintenance":
            scope = (
                "Solo respuestas personalizadas o sensibles."
                if spanish
                else "Personalized or sensitive responses only."
            )
        findings.append(
            Finding(
                code=code,
                kind="maintenance"
                if code in ("baseline", "cache_maintenance", "repeat")
                else "fix",
                title=text[int(spanish)],
                explanation=text[2 + int(spanish)],
                evidence=evidence,
                snippet=Snippet(language=language, code=snippet, scope=scope),
                priority=("low", "medium", "high")[urgency((code, penalty, evidence))],
                simple=plain_advice(code, locale),
            )
        )
    return Diagnosis(
        score=score,
        grade=grade,
        provisional=provisional,
        findings=findings,
        summary=plain_summary(metrics, tls, locale),
    )


def plain_summary(metrics: Measurements, tls: TLSInfo, locale: Literal["en", "es"]) -> PlainSummary:
    spanish = locale == "es"
    count, target = metrics.samples_collected, metrics.requested_samples
    checked = (
        f"Hicimos {count} comprobaciones de respuesta de las {target} previstas en esta dirección. "
        "Revisamos tiempos, errores, conexión cifrada e indicaciones que la respuesta da "
        "al navegador."
        if spanish
        else f"We made {count} response checks out of {target} planned at this address. "
        "We reviewed timings, errors, the encrypted connection and browser instructions "
        "in the response."
    )
    failures = metrics.http_errors + metrics.transport_errors
    if count == 0:
        assessment = (
            "No reunimos respuestas suficientes para evaluar la dirección. Esto no "
            "confirma que la aplicación esté caída."
            if spanish
            else "We did not collect responses to assess this address. This does not "
            "confirm an application outage."
        )
    elif failures:
        assessment = (
            f"Observamos fallos en {failures} de las {count} comprobaciones. "
            "Revisa primero esos fallos."
            if spanish
            else f"We observed failures in {failures} of {count} checks. "
            "Review these failures first."
        )
    else:
        assessment = (
            f"Las {count} comprobaciones respondieron sin fallos. "
            "Las recomendaciones indican qué conviene revisar o mantener."
            if spanish
            else f"All {count} checks responded without failures. "
            "The recommendations explain what to review or maintain."
        )
    if metrics.p95_ms is not None and metrics.p95_ms >= 500:
        assessment += (
            " Algunas respuestas tardaron más; esta prueba no identifica la causa."
            if spanish
            else " Some responses were slow; this check does not identify the cause."
        )
    if tls.verified is False:
        assessment += (
            " No se pudo verificar una conexión cifrada válida."
            if spanish
            else " A valid encrypted connection could not be verified."
        )
    caveat = (
        "Es una muestra pequeña de una sola dirección. No mide toda la aplicación ni su "
        "capacidad con muchos visitantes. "
        "La puntuación orienta; no certifica seguridad ni disponibilidad."
        if spanish
        else "This is a small sample of one address. It does not measure the entire app "
        "or its capacity with many visitors. "
        "The score is guidance, not a security or availability certification."
    )
    if metrics.partial or tls.verified is not True or tls.expires_at is None:
        caveat += (
            " Faltan muestras o datos del certificado; el resultado es provisional."
            if spanish
            else " Samples or certificate details are incomplete; the result is provisional."
        )
    if metrics.body_limited_samples:
        caveat += (
            " Se limitó la lectura de cuerpos de respuesta grandes. Los tiempos solo cubren "
            "la parte observada, no la descarga completa; la puntuación es provisional."
            if spanish
            else " Large response bodies were not fully read. "
            "Timings cover only the observed part, "
            "not the full download; the score is provisional."
        )
    return PlainSummary(checked=checked, assessment=assessment, caveat=caveat)
