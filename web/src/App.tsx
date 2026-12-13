import type { FormEvent } from "react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { AuditJob, Finding, Report } from "./api";
import { ApiError, runAudit, validPublicUrl } from "./api";
import type { Locale } from "./i18n";

const headerNames = [
  "strict-transport-security",
  "x-content-type-options",
  "content-security-policy",
  "cache-control",
  "etag",
  "content-encoding",
  "access-control-allow-origin",
  "content-type",
];

function Result({
  report,
  locale,
  announce,
}: {
  report: Report;
  locale: Locale;
  announce: (text: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage === "es" ? "es" : "en";
  const number = (value: number | null) =>
    value === null
      ? "—"
      : new Intl.NumberFormat(language, { maximumFractionDigits: 1 }).format(
          value,
        );
  const metrics = report.measurements;
  const diagnosis = report.diagnosis;
  const copy = async (finding: Finding) => {
    try {
      await navigator.clipboard.writeText(finding.snippet.code);
      announce("copied");
    } catch {
      announce("copyError");
    }
  };
  if (!metrics || !diagnosis)
    return (
      <section className="report">
        <p role="status">{t("legacy")}</p>
      </section>
    );
  const expiry = report.tls.expires_at ? new Date(report.tls.expires_at) : null;
  return (
    <section className="report" aria-labelledby="report-title">
      <div className="report-heading">
        <div>
          <p className="eyebrow">{t("completed")}</p>
          <h2 id="report-title" tabIndex={-1}>
            {report.final_url}
          </h2>
        </div>
        <span className="pill">
          {t("samples", {
            count: metrics.samples_collected,
            target: metrics.requested_samples,
          })}
        </span>
      </div>
      {metrics.partial && (
        <p className="notice">
          {t("partial", {
            count: metrics.samples_collected,
            target: metrics.requested_samples,
            reason: t(metrics.stop_reason),
          })}
        </p>
      )}
      <div className="metrics">
        <div className="score">
          <span className="metric-label">{t("score")}</span>
          <strong>{diagnosis.score}</strong>
          <span className="out-of">/ 100</span>
          <span className="detail">
            {diagnosis.grade
              ? t(`grade.${diagnosis.grade}`)
              : t("inconclusive")}
          </span>
          {diagnosis.provisional && (
            <span className="provisional">{t("provisional")}</span>
          )}
        </div>
        <div className="metric">
          <span className="metric-label">{t("latency")}</span>
          <strong>
            {number(metrics.p95_ms)}
            <small>ms</small>
          </strong>
          <span className="detail">
            {t("p50")}: {number(metrics.p50_ms)} ms · {t("maximum")}:{" "}
            {number(metrics.max_ms)} ms
          </span>
        </div>
        <div className="metric">
          <span className="metric-label">{t("errors")}</span>
          <strong>
            {number(
              metrics.error_rate === null ? null : metrics.error_rate * 100,
            )}
            <small>%</small>
          </strong>
          <span className="detail">
            {t("requests", { count: report.requests_used })}
          </span>
        </div>
        <div className="metric">
          <span className="metric-label">{t("tls")}</span>
          <strong className="tls-value">
            {report.tls.verified === true
              ? t("verified")
              : report.tls.verified === false
                ? t("unverified")
                : t("unknown")}
          </strong>
          <span className="detail">
            {report.tls.days_remaining === null
              ? t("unknown")
              : t("expiry", { days: Math.floor(report.tls.days_remaining) })}
          </span>
          {expiry && (
            <span className="detail">
              {t("expires", { date: expiry.toLocaleDateString(language) })}
            </span>
          )}
        </div>
      </div>
      <p className="method">{t("method")}</p>
      <p className="method">
        {t("statuses")}:{" "}
        {Object.entries(metrics.status_counts)
          .map(([status, count]) => `${status} × ${count}`)
          .join(" · ") || t("absent")}
      </p>
      <div className="findings-heading">
        <h3>{t("findings")}</h3>
        <p>{t("findingsNote")}</p>
      </div>
      {diagnosis.findings.map((finding, index) => (
        <article className="finding" key={finding.code}>
          <div className="finding-top">
            <span className="finding-number" aria-hidden="true">
              {String(index + 1).padStart(2, "0")}
            </span>
            <h4>{finding.title}</h4>
            <span className="finding-kind">{t(finding.kind)}</span>
          </div>
          <p className="evidence">
            {finding.evidence
              .map(
                (e) =>
                  `${t(`metric.${e.metric}`, { defaultValue: e.metric.replaceAll("_", " ") })}: ${number(e.value)}`,
              )
              .join(" · ")}
          </p>
          <p>{finding.explanation}</p>
          <div className="code-header">
            <span>{finding.snippet.language}</span>
            <button
              type="button"
              className="copy"
              onClick={() => void copy(finding)}
            >
              {t("copy")}
            </button>
          </div>
          <pre>
            <code>{finding.snippet.code}</code>
          </pre>
          <p className="scope">{finding.snippet.scope}</p>
        </article>
      ))}
      <details className="headers">
        <summary>{t("headers")}</summary>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t("headerName")}</th>
                <th>{t("headerValue")}</th>
              </tr>
            </thead>
            <tbody>
              {headerNames.map((name) => (
                <tr key={name}>
                  <th scope="row">{name}</th>
                  <td>{report.final_headers[name] || t("absent")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <p className="footnote">{t("snippets")}</p>
      <div className="report-meta">
        <span>{t("rules", { version: diagnosis.scoring_version })}</span>
        <span>
          {t("reportLanguage", {
            language: t(locale === "es" ? "spanish" : "english"),
          })}
        </span>
      </div>
    </section>
  );
}

export function App() {
  const { t, i18n } = useTranslation();
  const [url, setUrl] = useState("");
  const [job, setJob] = useState<AuditJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [notice, setNotice] = useState("");
  const [retryAt, setRetryAt] = useState(0);
  const [now, setNow] = useState(() => Date.now());
  const [copyStatus, setCopyStatus] = useState("");
  const inFlight = useRef(false);
  const controller = useRef<AbortController | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const locale: Locale = i18n.resolvedLanguage === "es" ? "es" : "en";
  const completed = job?.status === "completed";
  useEffect(() => {
    if (completed && !busy) document.getElementById("report-title")?.focus();
  }, [completed, busy]);
  const retrySeconds = Math.max(0, Math.ceil((retryAt - now) / 1000));
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    if (!retryAt) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [retryAt]);
  useEffect(() => {
    if (!copyStatus) return;
    const timer = setTimeout(() => setCopyStatus(""), 5000);
    return () => clearTimeout(timer);
  }, [copyStatus]);
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (inFlight.current || retrySeconds > 0) return;
    if (!validPublicUrl(url)) {
      setError(new ApiError("invalid_url"));
      input.current?.focus();
      return;
    }
    inFlight.current = true;
    const current = new AbortController();
    controller.current = current;
    setBusy(true);
    setError(null);
    setJob(null);
    setNotice("");
    try {
      await runAudit(url.trim(), locale, setJob, current.signal);
    } catch (failure) {
      if (current.signal.aborted) {
        setJob(null);
        setNotice("stopped");
      } else {
        const problem =
          failure instanceof ApiError ? failure : new ApiError("network");
        setError(problem);
        if (problem.retryAfter > 0) {
          setNow(Date.now());
          setRetryAt(Date.now() + problem.retryAfter * 1000);
        }
      }
    } finally {
      inFlight.current = false;
      setBusy(false);
      controller.current = null;
    }
  };
  return (
    <>
      <a className="skip" href="#main">
        {t("skip")}
      </a>
      <div className="shell">
        <header>
          <a className="brand" href="./" aria-label="ShipPulse">
            <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
              <path
                d="M1 16h6l4-10 6 18 4-10h8"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinejoin="round"
              />
            </svg>
            ShipPulse<span className="badge">{t("preview")}</span>
          </a>
          <label className="language">
            <span>{t("language")}</span>
            <select
              aria-label={t("language")}
              id="language"
              value={locale}
              onChange={(event) =>
                void i18n.changeLanguage(event.currentTarget.value)
              }
            >
              <option value="en">English</option>
              <option value="es">Español</option>
            </select>
          </label>
        </header>
        <main id="main">
          <section className="intro">
            <p className="eyebrow">{t("eyebrow")}</p>
            <h1>{t("headline")}</h1>
            <p className="lead">{t("lead")}</p>
          </section>
          <section className="audit-form" aria-labelledby="form-title">
            <h2 id="form-title">{t("formTitle")}</h2>
            <form onSubmit={(event) => void submit(event)} noValidate>
              <label htmlFor="url">{t("urlLabel")}</label>
              <div className="input-row">
                <input
                  ref={input}
                  id="url"
                  name="url"
                  type="url"
                  inputMode="url"
                  autoComplete="url"
                  placeholder="https://your-app.example/"
                  maxLength={2048}
                  value={url}
                  disabled={busy}
                  aria-invalid={error?.code === "invalid_url"}
                  aria-describedby={
                    error?.code === "invalid_url"
                      ? "url-help form-error"
                      : "url-help"
                  }
                  onChange={(event) => {
                    setUrl(event.currentTarget.value);
                    setError(null);
                    setRetryAt(0);
                  }}
                />
                <button
                  className="primary"
                  type="submit"
                  disabled={busy || retrySeconds > 0}
                >
                  {busy ? t("running") : t("run")}
                </button>
              </div>
              <p className="input-help" id="url-help">
                {t("help")}
              </p>
            </form>
            <p className="profile">{t("profile")}</p>
            <p className="wake">{t("wake")}</p>
          </section>
          {error && (
            <section id="form-error" className="notice error" role="alert">
              <h2>{t("errorTitle")}</h2>
              <p>
                {t(`error.${error.code}`, {
                  defaultValue: t("error.internal_error"),
                })}
              </p>
              {retrySeconds > 0 && (
                <p>{t("waitSeconds", { seconds: retrySeconds })}</p>
              )}
            </section>
          )}
          {notice && (
            <p className="notice" role="status">
              {t(notice)}
            </p>
          )}
          {busy && (
            <section className="progress" aria-live="polite" aria-atomic="true">
              <div>
                <span className="progress-dot" aria-hidden="true" />
                <h2>{t("waiting")}</h2>
              </div>
              <p>
                {t(
                  job?.status === "queued"
                    ? "queued"
                    : job?.stage || "validating",
                )}
              </p>
              <button
                type="button"
                className="secondary"
                onClick={() => controller.current?.abort()}
              >
                {t("stop")}
              </button>
            </section>
          )}
          {!busy && job?.status === "completed" && job.result && (
            <Result
              report={job.result}
              locale={job.locale}
              announce={setCopyStatus}
            />
          )}
          {!busy && !job && !error && !notice && (
            <section className="empty">
              <span className="empty-pulse" aria-hidden="true">
                ⌁
              </span>
              <h2>{t("awaitingTitle")}</h2>
              <p>{t("awaiting")}</p>
            </section>
          )}
          <aside className="sample-link">
            <a href="./sample/index.html">
              {t("sample")} <span aria-hidden="true">↗</span>
            </a>
            <p>{t("sampleHint")}</p>
          </aside>
        </main>
        <footer>
          <span>{t("footer")}</span>
          <a
            href="https://github.com/YonaZakkart/ship-pulse"
            target="_blank"
            rel="noopener noreferrer"
          >
            {t("source")}
          </a>
        </footer>
      </div>
      <p className="copy-status" role="status">
        {copyStatus ? t(copyStatus) : ""}
      </p>
    </>
  );
}
