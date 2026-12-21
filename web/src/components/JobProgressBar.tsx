import React from "react";
import type { JobProgress } from "../types";

interface JobProgressBarProps {
  status: string;
  progress: JobProgress | null | undefined;
}

function formatDuration(seconds: number | null | undefined): string | null {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 0) return null;
  const total = Math.round(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }
  return `${m}:${String(s).padStart(2, "0")}`;
}

export const JobProgressBar: React.FC<JobProgressBarProps> = ({
  status,
  progress,
}) => {
  const isActive = status === "RUN" || status === "HOLD";
  if (!isActive) return null;

  const isPaused = status === "HOLD";
  const pct =
    progress?.percent != null
      ? Math.max(0, Math.min(100, progress.percent))
      : null;
  const elapsed = formatDuration(progress?.elapsed_seconds);
  const eta = formatDuration(progress?.eta_seconds);

  return (
    <section
      className={`panel job-progress-panel ${isPaused ? "is-paused" : ""}`}
      aria-label="Job progress"
    >
      <div className="job-progress-header">
        <span className="job-progress-label">
          {isPaused ? "JOB PAUSED" : "JOB RUNNING"}
        </span>
        <span className="job-progress-pct">
          {pct != null ? `${Math.round(pct)}%` : "Running…"}
        </span>
      </div>

      <div
        className="job-progress-track"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct != null ? Math.round(pct) : undefined}
      >
        <div
          className={`job-progress-fill ${pct == null ? "indeterminate" : ""}`}
          style={pct != null ? { width: `${pct}%` } : undefined}
        />
      </div>

      {(elapsed || eta) && (
        <div className="job-progress-meta">
          <span>{elapsed ? `Elapsed ${elapsed}` : ""}</span>
          <span>{eta ? `ETA ${eta}` : ""}</span>
        </div>
      )}
    </section>
  );
};
