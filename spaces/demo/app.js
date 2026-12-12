'use strict';

const messages = {
  en: {
    skip: 'Skip to content', preview: 'PREVIEW', language: 'Language',
    eyebrow: 'DEPLOY. MEASURE. IMPROVE.', headline: 'Ship with evidence.',
    lead: 'From a slow response to a clear next step. Explore what an actionable reliability report looks like.',
    notice: 'Illustrative demo. These numbers are sample data. No website is contacted. Live audits and ASI:One integration are still in development.',
    reportLabel: 'SAMPLE REPORT / 001', profile: 'Gentle profile · 20 sample requests',
    scenario: 'Illustrative scenario', before: 'Before fixes', after: 'After fixes',
    score: 'Health score', latency: 'p95 latency', p95Detail: '95% of sample responses',
    errors: 'Error rate', tls: 'TLS certificate', valid: 'Valid', tlsDetail: 'Sample expiry: 62 days',
    findings: 'Three clear next steps.', findingsNote: 'Evidence first. Then the fix.',
    footnote: 'Sample snippets assume an Nginx deployment and require review. The final auditor will measure real evidence before recommending a fix.',
    nextLabel: 'WHAT COMES NEXT', nextTitle: 'One audit service. Two ways in.',
    web: 'Web dashboard', webDetail: 'Submit an HTTPS URL, follow progress, copy a fix.',
    agentDetail: 'Talk to the ShipPulse agent in English or Spanish.',
    footer: 'ShipPulse · Early project preview', source: 'View source ↗',
    copy: 'Copy snippet', copied: 'Snippet copied.', copyError: 'Copy unavailable. Select and copy the snippet manually.',
    beforeGrade: 'Needs Caching · sample', afterGrade: 'Production Ready · sample',
    beforeErrors: '1 error / 20 sample requests', afterErrors: '0 errors / 20 sample requests',
    title: 'ShipPulse · Sample report',
    beforeFindings: [
      ['Cache versioned static assets', 'Sample p95: 840 ms · Cache-Control: absent', 'Cache fingerprinted assets in the browser so repeat visits avoid unnecessary network trips. Keep dynamic and authenticated routes out of this rule.'],
      ['Send a content-type protection header', 'X-Content-Type-Options: missing in 20/20 sample responses', 'Tell browsers to respect declared content types. Apply this at the server level and verify it on error responses as well.'],
      ['Compress text responses', 'Content-Encoding: absent in 20/20 sample responses', 'Enable compression for text-based content and measure the result. Review sensitive responses before enabling compression globally.'],
    ],
    afterFindings: [
      ['Keep asset filenames content-addressed', 'Illustrative p95: 302 ms · Cache-Control: 31536000 s', 'The improved scenario assumes fingerprinted filenames. Preserve that invariant before caching assets for a year. This is not a measured improvement.'],
      ['Keep the protection header on every response', 'X-Content-Type-Options: nosniff in 20/20 sample responses', 'Retain the header when changing deployment configuration and check both successful and failed requests.'],
      ['Monitor compression after releases', 'Content-Encoding: gzip in 20/20 sample responses', 'Keep a simple compression policy for text assets and verify it after each release. These sample observations do not certify a real deployment.'],
    ],
  },
  es: {
    skip: 'Saltar al contenido', preview: 'DEMO', language: 'Idioma',
    eyebrow: 'DESPLIEGA. MIDE. MEJORA.', headline: 'Despliega con evidencia.',
    lead: 'De una respuesta lenta a un siguiente paso claro. Explora cómo se ve un informe de confiabilidad con correcciones concretas.',
    notice: 'Demo ilustrativa. Estas cifras son datos de ejemplo. No se contacta ningún sitio. Las auditorías reales y la integración con ASI:One siguen en desarrollo.',
    reportLabel: 'INFORME DE EJEMPLO / 001', profile: 'Perfil suave · 20 peticiones de ejemplo',
    scenario: 'Escenario ilustrativo', before: 'Antes de corregir', after: 'Después de corregir',
    score: 'Puntuación de salud', latency: 'Latencia p95', p95Detail: '95 % de las respuestas de ejemplo',
    errors: 'Tasa de errores', tls: 'Certificado TLS', valid: 'Válido', tlsDetail: 'Expiración de ejemplo: 62 días',
    findings: 'Tres siguientes pasos claros.', findingsNote: 'Primero la evidencia. Luego la solución.',
    footnote: 'Los snippets de ejemplo suponen un despliegue con Nginx y requieren revisión. El auditor final medirá evidencia real antes de recomendar una corrección.',
    nextLabel: 'LO QUE SIGUE', nextTitle: 'Un servicio de auditoría. Dos entradas.',
    web: 'Dashboard web', webDetail: 'Envía una URL HTTPS, sigue el progreso y copia una corrección.',
    agentDetail: 'Conversa con el agente ShipPulse en inglés o español.',
    footer: 'ShipPulse · Vista previa del proyecto', source: 'Ver código ↗',
    copy: 'Copiar snippet', copied: 'Snippet copiado.', copyError: 'No se pudo copiar. Selecciona y copia el snippet manualmente.',
    beforeGrade: 'Necesita caché · ejemplo', afterGrade: 'Listo para producción · ejemplo',
    beforeErrors: '1 error / 20 peticiones de ejemplo', afterErrors: '0 errores / 20 peticiones de ejemplo',
    title: 'ShipPulse · Informe de ejemplo',
    beforeFindings: [
      ['Cachear los archivos estáticos versionados', 'p95 de ejemplo: 840 ms · Cache-Control: ausente', 'Guarda en caché los archivos con hash para evitar peticiones innecesarias en visitas posteriores. Excluye las rutas dinámicas y autenticadas de esta regla.'],
      ['Enviar la cabecera de protección de tipo', 'X-Content-Type-Options: ausente en 20/20 respuestas de ejemplo', 'Indica al navegador que respete los tipos de contenido declarados. Aplica la regla a nivel de servidor y comprueba también las respuestas de error.'],
      ['Comprimir las respuestas de texto', 'Content-Encoding: ausente en 20/20 respuestas de ejemplo', 'Habilita compresión para contenido de texto y mide el resultado. Revisa las respuestas sensibles antes de habilitarla globalmente.'],
    ],
    afterFindings: [
      ['Conservar nombres de archivo basados en contenido', 'p95 ilustrativo: 302 ms · Cache-Control: 31536000 s', 'El escenario mejorado supone nombres con hash. Conserva esa condición antes de cachear archivos durante un año. Esta mejora no ha sido medida.'],
      ['Mantener la cabecera en todas las respuestas', 'X-Content-Type-Options: nosniff en 20/20 respuestas de ejemplo', 'Conserva la cabecera al cambiar la configuración de despliegue y revisa peticiones exitosas y fallidas.'],
      ['Revisar compresión después de cada despliegue', 'Content-Encoding: gzip en 20/20 respuestas de ejemplo', 'Mantén una política sencilla de compresión de texto y compruébala tras cada despliegue. Estas observaciones de ejemplo no certifican un sitio real.'],
    ],
  },
};

const snippets = [
  '# server context; fingerprinted assets only\nlocation /assets/ {\n    add_header Cache-Control "public, max-age=31536000, immutable";\n    add_header X-Content-Type-Options "nosniff" always;\n}',
  '# server context; retain in locations overriding add_header\nadd_header X-Content-Type-Options "nosniff" always;',
  '# http or server context; review sensitive response policies\ngzip on;\ngzip_vary on;\ngzip_types text/css application/javascript application/json;',
];

let locale = 'en';
let scenario = 'before';
let statusTimer;
try {
  const saved = localStorage.getItem('shippulse:demo:locale');
  if (saved === 'es' || saved === 'en') locale = saved;
} catch { /* The demo works when browser storage is unavailable. */ }

const language = document.querySelector('#language');
const status = document.querySelector('#copy-status');

function render() {
  const t = messages[locale];
  document.documentElement.lang = locale;
  document.title = t.title;
  language.value = locale;
  document.querySelectorAll('[data-i18n]').forEach((element) => {
    element.textContent = t[element.dataset.i18n];
  });
  document.querySelector('#scenarios').setAttribute('aria-label', t.scenario);
  document.querySelectorAll('[data-scenario]').forEach((button) => {
    button.setAttribute('aria-pressed', String(button.dataset.scenario === scenario));
  });
  const after = scenario === 'after';
  const format = new Intl.NumberFormat(locale);
  document.querySelector('#score').textContent = format.format(after ? 92 : 64);
  document.querySelector('#p95').textContent = format.format(after ? 302 : 840);
  document.querySelector('#error-rate').textContent = format.format(after ? 0 : 5);
  document.querySelector('#grade').textContent = t[`${scenario}Grade`];
  document.querySelector('#error-detail').textContent = t[`${scenario}Errors`];
  const container = document.querySelector('#findings');
  container.replaceChildren();
  t[`${scenario}Findings`].forEach(([title, evidence, explanation], index) => {
    const article = document.createElement('article');
    article.className = 'finding';
    const heading = document.createElement('div');
    heading.className = 'finding-top';
    const number = document.createElement('span');
    number.className = 'finding-number';
    number.textContent = String(index + 1).padStart(2, '0');
    const name = document.createElement('h4');
    name.textContent = title;
    heading.append(number, name);
    const proof = document.createElement('span');
    proof.className = 'evidence';
    proof.textContent = evidence;
    const detail = document.createElement('p');
    detail.textContent = explanation;
    const codeHeading = document.createElement('div');
    codeHeading.className = 'code-header';
    const file = document.createElement('span');
    file.textContent = 'nginx.conf';
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'copy';
    copy.textContent = t.copy;
    copy.setAttribute('aria-label', `${t.copy}: ${title}`);
    copy.addEventListener('click', async () => {
      clearTimeout(statusTimer);
      try {
        await navigator.clipboard.writeText(snippets[index]);
        status.textContent = messages[locale].copied;
      } catch {
        status.textContent = messages[locale].copyError;
      }
      statusTimer = setTimeout(() => { status.textContent = ''; }, 6000);
    });
    codeHeading.append(file, copy);
    const pre = document.createElement('pre');
    pre.tabIndex = 0;
    const code = document.createElement('code');
    code.textContent = snippets[index];
    pre.append(code);
    article.append(heading, proof, detail, codeHeading, pre);
    container.append(article);
  });
  clearTimeout(statusTimer);
  status.textContent = '';
}

language.addEventListener('change', () => {
  locale = language.value === 'es' ? 'es' : 'en';
  try { localStorage.setItem('shippulse:demo:locale', locale); } catch { /* Optional preference. */ }
  render();
});
document.querySelectorAll('[data-scenario]').forEach((button) => {
  button.addEventListener('click', () => {
    scenario = button.dataset.scenario === 'after' ? 'after' : 'before';
    render();
  });
});
render();
