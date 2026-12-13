import type { FormEvent } from "react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { AuditJob } from "./api";
import { ApiError, runAudit, validPublicUrl } from "./api";
import type { Locale } from "./i18n";
import { Review } from "./Review";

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
            <Review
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
