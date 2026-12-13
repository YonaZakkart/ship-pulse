import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Finding, Report } from "./api";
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

function Snippet({
  finding,
  copy,
}: {
  finding: Finding;
  copy: (finding: Finding) => Promise<void>;
}) {
  const { t } = useTranslation();
  return (
    <>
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
    </>
  );
}

export function Review({
  report,
  locale,
  announce,
}: {
  report: Report;
  locale: Locale;
  announce: (text: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [mode, setMode] = useState<"technical" | "simple">("technical");
  const language = i18n.resolvedLanguage === "es" ? "es" : "en";
  const number = (value: number | null) =>
    value === null
      ? "—"
      : new Intl.NumberFormat(language, { maximumFractionDigits: 1 }).format(
          value,
        );
  const metrics = report.measurements;
  const diagnosis = report.diagnosis;
  const canSimplify =
    !!diagnosis?.summary && diagnosis.findings.every((f) => !!f.simple);
  const simple = mode === "simple" && canSimplify;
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
      {!!metrics.body_limited_samples && (
        <p className="notice" role="note">
          {t("bodyLimited", { count: metrics.body_limited_samples })}
        </p>
      )}
      <div className="review-toolbar">
        <span>{t("readingMode")}</span>
        <fieldset className="segmented" aria-label={t("readingMode")}>
          <button
            type="button"
            aria-pressed={!simple}
            onClick={() => setMode("technical")}
          >
            {t("technical")}
          </button>
          <button
            type="button"
            aria-pressed={simple}
            disabled={!canSimplify}
            onClick={() => setMode("simple")}
          >
            {t("simpleLanguage")}
          </button>
        </fieldset>
      </div>
      {!canSimplify && <p className="method">{t("simpleUnavailable")}</p>}
      {simple && diagnosis.summary && (
        <section className="plain-summary" aria-labelledby="summary-title">
          <h3 id="summary-title">{t("whatWeChecked")}</h3>
          <p>{diagnosis.summary.checked}</p>
          <p className="assessment">{diagnosis.summary.assessment}</p>
          <p className="summary-caveat">{diagnosis.summary.caveat}</p>
        </section>
      )}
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
          <span className="metric-label">
            {t(simple ? "simpleLatency" : "latency")}
          </span>
          <strong>
            {number(metrics.p95_ms)}
            <small>ms</small>
          </strong>
          <span className="detail">
            {t(simple ? "simpleP50" : "p50")}: {number(metrics.p50_ms)} ms ·{" "}
            {t("maximum")}: {number(metrics.max_ms)} ms
          </span>
        </div>
        <div className="metric">
          <span className="metric-label">
            {t(simple ? "simpleErrors" : "errors")}
          </span>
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
          <span className="metric-label">
            {t(simple ? "simpleTls" : "tls")}
          </span>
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
      {simple && <p className="method">{t("milliseconds")}</p>}
      {!simple && <p className="method">{t("method")}</p>}
      {!simple && (
        <p className="method">
          {t("statuses")}:{" "}
          {Object.entries(metrics.status_counts)
            .map(([status, count]) => `${status} × ${count}`)
            .join(" · ") || t("absent")}
        </p>
      )}
      <div className="findings-heading">
        <h3>{t("findings")}</h3>
        <p>{t("findingsPriority")}</p>
      </div>
      {diagnosis.findings.map((finding, index) => (
        <article className="finding" key={finding.code}>
          <div className="finding-top">
            <span className="finding-number" aria-hidden="true">
              {String(index + 1).padStart(2, "0")}
            </span>
            <h4>
              {simple && finding.simple ? finding.simple.title : finding.title}
            </h4>
            <span
              className={`finding-kind priority-${finding.priority || "low"}`}
            >
              {finding.priority
                ? t(`priority.${finding.priority}`)
                : t(finding.kind)}
            </span>
          </div>
          {!simple && (
            <p className="evidence">
              {finding.evidence
                .map(
                  (e) =>
                    `${t(`metric.${e.metric}`, { defaultValue: e.metric.replaceAll("_", " ") })}: ${number(e.value)}`,
                )
                .join(" · ")}
            </p>
          )}
          <p>
            {simple && finding.simple
              ? finding.simple.meaning
              : finding.explanation}
          </p>
          {finding.simple && (
            <dl className="finding-actions">
              <dt>{t("whatToDo")}</dt>
              <dd>{finding.simple.action}</dd>
              <dt>{t("howToCheck")}</dt>
              <dd>{finding.simple.check}</dd>
            </dl>
          )}
          {simple ? (
            <details className="technical-example">
              <summary>{t("technicalExample")}</summary>
              <Snippet finding={finding} copy={copy} />
            </details>
          ) : (
            <Snippet finding={finding} copy={copy} />
          )}
        </article>
      ))}
      <details className="headers">
        <summary>{t(simple ? "technicalHeaders" : "headers")}</summary>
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
