import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { AuditJob } from "./api";

const steps = [
  "service",
  "queue",
  "target",
  "https",
  "samples",
  "report",
] as const;
const stageIndex = {
  validating: 2,
  inspecting: 3,
  measuring: 4,
  diagnosing: 5,
};

export function AuditProgress({
  job,
  startedAt,
  onStop,
}: {
  job: AuditJob | null;
  startedAt: number;
  onStop: () => void;
}) {
  const { t } = useTranslation();
  const [now, setNow] = useState(() => performance.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(performance.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const elapsed = Math.max(0, Math.floor((now - startedAt) / 1000));
  const time = `${Math.floor(elapsed / 60)
    .toString()
    .padStart(2, "0")}:${(elapsed % 60).toString().padStart(2, "0")}`;
  const current = !job
    ? 0
    : job.status === "queued"
      ? 1
      : stageIndex[job.stage];
  const status = !job
    ? "connecting"
    : job.status === "queued"
      ? "queued"
      : job.stage;
  const snapshot = job?.progress;
  const sampling = current >= 4 && snapshot != null;
  return (
    <section className="progress" aria-labelledby="progress-title">
      <div className="progress-heading">
        <h2 id="progress-title">{t("waiting")}</h2>
        <span className="elapsed" role="timer" aria-live="off">
          {t("elapsed", { time })}
        </span>
      </div>
      <ol className="progress-steps" aria-label={t("auditSteps")}>
        {steps.map((step, index) => (
          <li
            key={step}
            data-state={
              index < current
                ? "done"
                : index === current
                  ? "current"
                  : "pending"
            }
            aria-current={index === current ? "step" : undefined}
          >
            <span className="step-marker" aria-hidden="true">
              {index < current ? "✓" : index + 1}
            </span>
            <span>
              {t(`steps.${step}`)}
              <span className="visually-hidden">
                :{" "}
                {t(
                  index < current
                    ? "stepDone"
                    : index === current
                      ? "stepCurrent"
                      : "stepPending",
                )}
              </span>
            </span>
          </li>
        ))}
      </ol>
      <p className="progress-status" role="status" aria-atomic="true">
        {t(status)}
        {snapshot && (
          <span>
            {t("finishedSamples", {
              count: snapshot.samples_completed,
              target: snapshot.samples_target,
            })}
          </span>
        )}
      </p>
      <label className="progress-label" htmlFor="sample-progress">
        {t(sampling ? "sampleProgress" : "preparingCheck")}
      </label>
      <progress
        id="sample-progress"
        max={snapshot?.samples_target || 10}
        value={sampling ? snapshot.samples_completed : undefined}
      />
      <p className="progress-help">
        {!job
          ? t(elapsed >= 8 ? "connectingSlow" : "connectingHelp")
          : t(
              !snapshot
                ? "waitingUpdateHelp"
                : snapshot.samples_completed === 0
                  ? "firstSampleHelp"
                  : "sampleProgressHelp",
            )}
      </p>
      <div className="progress-actions">
        <button type="button" className="secondary" onClick={onStop}>
          {t("stop")}
        </button>
        <p>{t("stopHelp")}</p>
      </div>
    </section>
  );
}
