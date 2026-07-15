import type { Job } from "../types";

interface Props {
  job: Job;
  onCancel: () => void;
}

function StageIcon({ state }: { state: string }) {
  if (state === "done") return <span className="stage-icon done">✓</span>;
  if (state === "running") return <span className="stage-icon spinner" aria-label="running" />;
  if (state === "error") return <span className="stage-icon error">✕</span>;
  return <span className="stage-icon pending">·</span>;
}

export default function ProgressView({ job, onCancel }: Props) {
  const ocrRunning = job.stages[0] === "running";
  const pct =
    ocrRunning && job.ocr_page && job.ocr_total
      ? Math.min(100, Math.round((job.ocr_page / job.ocr_total) * 100))
      : null;

  return (
    <div className="progress">
      <h2 className="job-title">{job.title}</h2>
      <ol className="stages">
        {job.stage_names.map((name, i) => (
          <li key={name} className={`stage ${job.stages[i]}`}>
            <StageIcon state={job.stages[i]} />
            <span className="stage-name">{name}</span>
            {i === 0 && ocrRunning && job.ocr_total && (
              <span className="stage-detail">
                page {job.ocr_page ?? 0} / {job.ocr_total}
                {pct !== null && ` · ${pct}%`}
              </span>
            )}
          </li>
        ))}
      </ol>
      {ocrRunning && pct !== null && (
        <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
          <div className="bar-fill" style={{ width: `${pct}%` }} />
        </div>
      )}
      {job.log_tail.length > 0 && (
        <details className="log">
          <summary>Log</summary>
          <pre>{job.log_tail.join("\n")}</pre>
        </details>
      )}
      <button type="button" className="ghost" onClick={onCancel}>
        Cancel
      </button>
    </div>
  );
}
