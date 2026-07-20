import { fileUrl } from "../api";
import type { Job } from "../types";

interface Props {
  job: Job;
  onReset: () => void;
}

const LABELS: Record<string, string> = {
  "book.epub": "EPUB",
  "book.mobi": "MOBI",
  "book.azw3": "AZW3",
  "book.md": "Markdown",
};

export default function ResultView({ job, onReset }: Props) {
  if (job.state === "done") {
    return (
      <div className="result">
        <div className="result-mark done" aria-hidden>
          ✓
        </div>
        <h2>{job.title}</h2>
        <p>Conversion finished.</p>
        <div className="downloads">
          {job.files.map((name) => (
            <a
              key={name}
              className={name === "book.md" ? "ghost" : "primary"}
              href={fileUrl(job.id, name)}
              download
            >
              Download {LABELS[name] ?? name}
            </a>
          ))}
        </div>
        <button type="button" className="link" onClick={onReset}>
          Convert another book
        </button>
      </div>
    );
  }

  return (
    <div className="result">
      <div className={`result-mark ${job.state}`} aria-hidden>
        {job.state === "error" ? "✕" : "◼"}
      </div>
      <h2>{job.state === "error" ? "Conversion failed" : "Cancelled"}</h2>
      {job.error && <pre className="error-detail">{job.error}</pre>}
      <button type="button" className="primary" onClick={onReset}>
        Try again
      </button>
    </div>
  );
}
