import i18n from "i18next";
import { initReactI18next } from "react-i18next";

export type Locale = "en" | "es";
const en = {
  skip: "Skip to content",
  language: "Language",
  preview: "LIVE PREVIEW",
  eyebrow: "DEPLOY. MEASURE. IMPROVE.",
  headline: "Ship with evidence.",
  lead: "A gentle reliability check for your deployment. Get measured timings, HTTPS details, and three clear next steps.",
  formTitle: "Check your deployment",
  urlLabel: "Public application URL",
  run: "Run check",
  running: "Checking…",
  help: "Public HTTPS URLs only. Keep credentials and private links out of the URL.",
  profile: "10 target samples · 20 requests maximum · 5-minute domain cooldown",
  wake: "The first request may take longer while the free service wakes up.",
  reopenRecent: "View recent report",
  recentAvailable:
    "You can reopen your recent report without another request to the site. A new check is available in {{seconds}} s.",
  recentReopened: "Showing your previous report; no new check was run.",
  recentRetry: "You can run a new check in {{seconds}} s.",
  recentReady: "Showing your previous report. You can now run a new check.",
  bodyLimited:
    "{{count}} response checks reached the body-size safety limit. HTTP status, HTTPS and header evidence is retained. Timings cover only the observed part, not a full download; the score is provisional.",
  sample: "Explore an example report",
  sampleHint: "Illustrative data. No website is contacted.",
  awaitingTitle: "Your evidence starts with a URL.",
  awaiting:
    "Run a small check of your application, then review the measured evidence and suggested changes.",
  waiting: "Your check is in progress",
  connecting: "Connecting to the audit service",
  connectingHelp:
    "Waiting for the service to accept your check. No target validation has been reported yet.",
  connectingSlow:
    "Still connecting. The free service may be waking up; this time is separate from your app's response time.",
  elapsed: "Elapsed {{time}}",
  auditSteps: "Check stages",
  steps: {
    service: "Connect",
    queue: "Queue",
    target: "Validate target",
    https: "Check HTTPS",
    samples: "Collect samples",
    report: "Prepare report",
  },
  stepDone: "finished",
  stepCurrent: "in progress",
  stepPending: "upcoming",
  finishedSamples: "{{count}} / {{target}} samples finished",
  sampleProgress: "Response samples",
  preparingCheck: "Preparing your check",
  firstSampleHelp:
    "Waiting for the first response check to finish. DNS, HTTPS and redirects can take several seconds.",
  sampleProgressHelp:
    "The bar counts finished response checks, including failed attempts. It is not a prediction of remaining time.",
  waitingUpdateHelp:
    "Waiting for the next progress update. The elapsed timer keeps running.",
  stopHelp:
    "Stops waiting on this page. The server may still finish the bounded check.",
  stop: "Stop waiting",
  stopped: "Waiting stopped. The server may still finish the bounded check.",
  queued: "Queued",
  validating: "Validating the target",
  inspecting: "Inspecting HTTPS and headers",
  measuring: "Measuring responses",
  diagnosing: "Preparing next steps",
  completed: "CHECK COMPLETE",
  score: "Health score",
  latency: "p95 response time",
  errors: "Error rate",
  tls: "HTTPS certificate",
  verified: "Verified",
  unverified: "Not verified",
  unknown: "Not measured",
  provisional: "Provisional",
  inconclusive: "Insufficient evidence for a grade",
  partial:
    "Partial sample: {{count}} of {{target}} collected. The {{reason}} limit stopped this check.",
  deadline: "time",
  request_budget: "request",
  samples: "{{count}} / {{target}} samples",
  requests: "{{count}} HTTP requests",
  p50: "p50",
  statuses: "HTTP responses, including redirects",
  maximum: "Maximum",
  expiry: "{{days}} days until expiry",
  expires: "Expires {{date}}",
  findings: "Three clear next steps.",
  findingsNote: "Observed evidence, then an action to review.",
  readingMode: "Reading mode",
  technical: "Technical",
  simpleLanguage: "Plain language",
  simpleUnavailable:
    "Plain-language explanations require the updated backend. This report remains available in technical mode.",
  whatWeChecked: "What we checked and what it means",
  whatToDo: "What to do",
  howToCheck: "How to check the change",
  technicalExample: "Show technical example and scope",
  technicalHeaders: "Show technical response headers",
  findingsPriority: "The most urgent issues come first.",
  simpleLatency: "Response time (slower checks)",
  simpleErrors: "Checks that failed",
  simpleTls: "Encrypted connection",
  simpleP50: "Typical response",
  milliseconds:
    "ms means milliseconds: 1,000 ms is one second. The response-time value describes the slower end of this small sample.",
  priority: {
    high: "High priority",
    medium: "Medium priority",
    low: "Follow up",
  },
  fix: "Review",
  maintenance: "Maintain",
  copy: "Copy snippet",
  copied: "Snippet copied.",
  copyError: "Copy unavailable. Select the snippet and copy it manually.",
  method:
    "Fresh HTTPS connections, including DNS and redirects. Percentiles use nearest rank. This is a small snapshot, not a load test.",
  rules: "Deterministic rules · {{version}}",
  reportLanguage: "Report language: {{language}}",
  english: "English",
  spanish: "Spanish",
  headers: "Final response headers",
  headerName: "Header",
  headerValue: "Observed value",
  absent: "Not observed",
  snippets:
    "Review each example for your stack and its stated scope before applying it.",
  legacy:
    "This API is still returning a basic inspection. The full report will be available after the backend update.",
  footer: "ShipPulse · A small check before the next release",
  source: "View source ↗",
  waitingLimit:
    "The waiting limit was reached. Check again later; do not submit repeatedly.",
  errorTitle: "The check could not finish",
  waitSeconds: "Please wait {{seconds}} seconds before trying again.",
  metric: {
    error_rate: "Error rate (0–1)",
    error_count: "Failed samples",
    samples: "Samples",
    p95_ms: "p95 (ms)",
    tls_verified: "TLS verified (0/1)",
    certificate_days_remaining: "Certificate days remaining",
    tls_metadata_available: "TLS metadata available (0/1)",
    hsts_enabled: "HSTS enabled (0/1)",
    nosniff_enabled: "nosniff enabled (0/1)",
    csp_header_present: "CSP observed (0/1)",
    cache_control_present: "Cache policy observed (0/1)",
    requested_samples: "Target samples",
    http_requests: "HTTP requests",
  },
  grade: {
    "Production Ready": "Production Ready",
    "Needs Caching": "Needs Caching",
    "Bottleneck Detected": "Bottleneck Detected",
    Critical: "Critical",
    "Review Recommended": "Configuration review recommended",
  },
  error: {
    invalid_url:
      "Enter a public HTTPS URL without credentials, a fragment, or a nonstandard port.",
    invalid_request: "Check the URL and language, then try again.",
    non_public_target:
      "This URL resolves to a private or disallowed address. Use a public deployment.",
    dns_unavailable:
      "The target domain could not be resolved. Check the address and try later.",
    domain_cooldown:
      "This domain was recently checked. Wait for its cooldown to end.",
    rate_limited:
      "The inspection limit has been reached. Please try again later.",
    busy: "The inspection service is busy. Please try again later.",
    http_error: "The target could not be reached within the connection limits.",
    deadline_exceeded: "The check exceeded its time limit. Try again later.",
    response_too_large:
      "The target response exceeded the gentle profile's size limit.",
    redirect_limit: "The target exceeded the redirect limit.",
    redirect_loop: "The target has a redirect loop.",
    invalid_redirect: "A redirect leads to an invalid or disallowed URL.",
    request_budget_exhausted:
      "The request budget was exhausted. Try a direct public URL.",
    service_shutdown: "The service restarted before the check finished.",
    not_found:
      "This check expired or the service restarted. Start a new check after the domain cooldown.",
    internal_error:
      "The service could not complete this check. Please try later.",
    network:
      "The service could not be reached. It may be waking up; please try again later.",
    invalid_response:
      "The service returned an unexpected response. Please try again later.",
    poll_timeout:
      "The waiting limit was reached. Try again later instead of repeatedly submitting.",
  },
};
const es = {
  skip: "Saltar al contenido",
  language: "Idioma",
  preview: "VISTA PREVIA",
  eyebrow: "DESPLIEGA. MIDE. MEJORA.",
  headline: "Despliega con evidencia.",
  lead: "Una revisión suave de tu despliegue. Obtén tiempos medidos, datos HTTPS y tres siguientes pasos claros.",
  formTitle: "Revisa tu despliegue",
  urlLabel: "URL pública de la aplicación",
  run: "Iniciar revisión",
  running: "Revisando…",
  help: "Solo URLs HTTPS públicas. Evita credenciales y enlaces privados en la URL.",
  profile:
    "Objetivo: 10 muestras · Máximo: 20 peticiones · Espera por dominio: 5 minutos",
  wake: "La primera petición puede tardar más mientras despierta el servicio gratuito.",
  reopenRecent: "Ver informe reciente",
  recentAvailable:
    "Puedes reabrir tu informe reciente sin otra petición al sitio. Podrás iniciar una nueva revisión en {{seconds}} s.",
  recentReopened:
    "Mostramos tu informe anterior; no se hizo una revisión nueva.",
  recentRetry: "Podrás iniciar otra en {{seconds}} s.",
  recentReady:
    "Mostramos tu informe anterior. Ya puedes iniciar una revisión nueva.",
  bodyLimited:
    "{{count}} comprobaciones alcanzaron el límite de seguridad del cuerpo de respuesta. Se conserva la evidencia HTTP, HTTPS y de cabeceras. Los tiempos solo cubren la parte observada, no una descarga completa; la puntuación es provisional.",
  sample: "Explorar un informe de ejemplo",
  sampleHint: "Datos ilustrativos. No se contacta ningún sitio.",
  awaitingTitle: "La evidencia empieza con una URL.",
  awaiting:
    "Haz una revisión pequeña de tu aplicación y consulta la evidencia medida y los cambios sugeridos.",
  waiting: "Tu revisión está en curso",
  connecting: "Conectando con el servicio de auditoría",
  connectingHelp:
    "Esperando a que el servicio acepte la revisión. Aún no se ha informado una validación del destino.",
  connectingSlow:
    "Seguimos conectando. El servicio gratuito puede estar despertando; este tiempo es independiente de la respuesta de tu aplicación.",
  elapsed: "Transcurrido {{time}}",
  auditSteps: "Etapas de la revisión",
  steps: {
    service: "Conectar",
    queue: "Cola",
    target: "Validar destino",
    https: "Revisar HTTPS",
    samples: "Tomar muestras",
    report: "Preparar informe",
  },
  stepDone: "terminado",
  stepCurrent: "en curso",
  stepPending: "pendiente",
  finishedSamples: "{{count}} / {{target}} muestras terminadas",
  sampleProgress: "Muestras de respuesta",
  preparingCheck: "Preparando la revisión",
  firstSampleHelp:
    "Esperando a que termine la primera comprobación. DNS, HTTPS y redirecciones pueden tardar varios segundos.",
  sampleProgressHelp:
    "La barra cuenta comprobaciones terminadas, incluidos los intentos fallidos. No predice el tiempo restante.",
  waitingUpdateHelp:
    "Esperando la siguiente actualización de progreso. El tiempo transcurrido sigue avanzando.",
  stopHelp:
    "Deja de esperar en esta página. El servidor puede terminar la revisión acotada.",
  stop: "Dejar de esperar",
  stopped:
    "Se dejó de esperar. El servidor puede terminar la revisión acotada.",
  queued: "En cola",
  validating: "Validando el destino",
  inspecting: "Inspeccionando HTTPS y cabeceras",
  measuring: "Midiendo respuestas",
  diagnosing: "Preparando siguientes pasos",
  completed: "REVISIÓN COMPLETA",
  score: "Puntuación de salud",
  latency: "Tiempo de respuesta p95",
  errors: "Tasa de errores",
  tls: "Certificado HTTPS",
  verified: "Verificado",
  unverified: "No verificado",
  unknown: "No medido",
  provisional: "Provisional",
  inconclusive: "Evidencia insuficiente para calificar",
  partial:
    "Muestra parcial: {{count}} de {{target}}. El límite de {{reason}} detuvo la revisión.",
  deadline: "tiempo",
  request_budget: "peticiones",
  samples: "{{count}} / {{target}} muestras",
  requests: "{{count}} peticiones HTTP",
  p50: "p50",
  statuses: "Respuestas HTTP, incluidas redirecciones",
  maximum: "Máximo",
  expiry: "{{days}} días hasta caducar",
  expires: "Caduca el {{date}}",
  findings: "Tres siguientes pasos claros.",
  findingsNote: "Primero la evidencia, después una acción para revisar.",
  readingMode: "Modo de lectura",
  technical: "Técnico",
  simpleLanguage: "Lenguaje simple",
  simpleUnavailable:
    "Las explicaciones sencillas requieren el backend actualizado. Este informe sigue disponible en modo técnico.",
  whatWeChecked: "Qué revisamos y qué significa",
  whatToDo: "Qué hacer",
  howToCheck: "Cómo comprobar el cambio",
  technicalExample: "Ver ejemplo técnico y su alcance",
  technicalHeaders: "Ver cabeceras técnicas de la respuesta",
  findingsPriority: "Primero los problemas más urgentes.",
  simpleLatency: "Tiempo de respuesta (casos lentos)",
  simpleErrors: "Comprobaciones que fallaron",
  simpleTls: "Conexión cifrada",
  simpleP50: "Respuesta habitual",
  milliseconds:
    "ms significa milisegundos: 1.000 ms es un segundo. El tiempo mostrado describe las respuestas más lentas de esta pequeña muestra.",
  priority: {
    high: "Prioridad alta",
    medium: "Prioridad media",
    low: "Seguimiento",
  },
  fix: "Revisar",
  maintenance: "Mantener",
  copy: "Copiar snippet",
  copied: "Snippet copiado.",
  copyError: "No se pudo copiar. Selecciona el snippet y cópialo manualmente.",
  method:
    "Conexiones HTTPS nuevas, con DNS y redirecciones. Percentiles por rango más cercano. Es una muestra pequeña, no una prueba de carga.",
  rules: "Reglas deterministas · {{version}}",
  reportLanguage: "Idioma del informe: {{language}}",
  english: "Inglés",
  spanish: "Español",
  headers: "Cabeceras de la respuesta final",
  headerName: "Cabecera",
  headerValue: "Valor observado",
  absent: "No observada",
  snippets:
    "Revisa cada ejemplo según tu stack y el alcance indicado antes de aplicarlo.",
  legacy:
    "Esta API todavía devuelve una inspección básica. El informe completo estará disponible tras actualizar el backend.",
  footer: "ShipPulse · Una revisión pequeña antes del siguiente despliegue",
  source: "Ver código ↗",
  waitingLimit:
    "Se alcanzó el límite de espera. Revisa más tarde sin enviar solicitudes repetidas.",
  errorTitle: "La revisión no pudo terminar",
  waitSeconds: "Espera {{seconds}} segundos antes de intentarlo de nuevo.",
  metric: {
    error_rate: "Tasa de errores (0–1)",
    error_count: "Muestras fallidas",
    samples: "Muestras",
    p95_ms: "p95 (ms)",
    tls_verified: "TLS verificado (0/1)",
    certificate_days_remaining: "Días restantes del certificado",
    tls_metadata_available: "Datos TLS disponibles (0/1)",
    hsts_enabled: "HSTS activo (0/1)",
    nosniff_enabled: "nosniff activo (0/1)",
    csp_header_present: "CSP observada (0/1)",
    cache_control_present: "Política de caché observada (0/1)",
    requested_samples: "Objetivo de muestras",
    http_requests: "Peticiones HTTP",
  },
  grade: {
    "Production Ready": "Listo para producción",
    "Needs Caching": "Requiere revisar la caché",
    "Bottleneck Detected": "Cuello de botella detectado",
    Critical: "Crítico",
    "Review Recommended": "Conviene revisar la configuración",
  },
  error: {
    invalid_url:
      "Introduce una URL HTTPS pública sin credenciales, fragmento ni puerto no estándar.",
    invalid_request: "Revisa la URL y el idioma e inténtalo de nuevo.",
    non_public_target:
      "La URL resuelve a una dirección privada o no permitida. Usa un despliegue público.",
    dns_unavailable:
      "No se pudo resolver el dominio. Revisa la dirección e inténtalo más tarde.",
    domain_cooldown:
      "Este dominio se revisó recientemente. Espera a que termine su pausa.",
    rate_limited: "Se alcanzó el límite de inspecciones. Inténtalo más tarde.",
    busy: "El servicio de inspección está ocupado. Inténtalo más tarde.",
    http_error:
      "No se pudo conectar al destino dentro de los límites de tiempo.",
    deadline_exceeded:
      "La revisión superó el tiempo límite. Inténtalo más tarde.",
    response_too_large:
      "La respuesta superó el límite de tamaño del perfil suave.",
    redirect_limit: "El destino superó el límite de redirecciones.",
    redirect_loop: "El destino tiene un bucle de redirecciones.",
    invalid_redirect:
      "Una redirección lleva a una URL inválida o no permitida.",
    request_budget_exhausted:
      "Se agotó el presupuesto de peticiones. Prueba una URL pública directa.",
    service_shutdown: "El servicio se reinició antes de terminar la revisión.",
    not_found:
      "La revisión caducó o el servicio se reinició. Inicia otra tras la espera por dominio.",
    internal_error:
      "El servicio no pudo completar esta revisión. Inténtalo más tarde.",
    network:
      "No se pudo conectar al servicio. Puede estar despertándose; inténtalo más tarde.",
    invalid_response:
      "El servicio devolvió una respuesta inesperada. Inténtalo más tarde.",
    poll_timeout:
      "Se alcanzó el límite de espera. Inténtalo más tarde sin enviar solicitudes repetidas.",
  },
};

let locale: Locale = "en";
try {
  if (localStorage.getItem("shippulse:locale") === "es") locale = "es";
} catch {
  /* Optional storage. */
}
i18n.on("languageChanged", (language) => {
  document.documentElement.lang = language === "es" ? "es" : "en";
  try {
    localStorage.setItem("shippulse:locale", language);
  } catch {
    /* Optional storage. */
  }
});
export const ready = i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, es: { translation: es } },
  lng: locale,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});
export default i18n;
