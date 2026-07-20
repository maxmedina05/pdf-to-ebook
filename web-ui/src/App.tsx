import { useCallback, useEffect, useState } from "react";
import { cancelJob, createJob, getJob, getLanguages } from "./api";
import type { Job, Language } from "./types";
import Dropzone from "./components/Dropzone";
import OptionsForm from "./components/OptionsForm";
import ProgressView from "./components/ProgressView";
import ResultView from "./components/ResultView";

const POLL_MS = 2000;
const TERMINAL = new Set(["done", "error", "cancelled"]);

export default function App() {
  const [languages, setLanguages] = useState<Language[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);

  useEffect(() => {
    getLanguages()
      .then(setLanguages)
      .catch(() => setBanner("Could not reach the server."));
  }, []);

  useEffect(() => {
    if (!job || TERMINAL.has(job.state)) return;
    const timer = setInterval(async () => {
      try {
        setJob(await getJob(job.id));
      } catch {
        // transient poll failure; keep trying
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [job]);

  const submit = useCallback(
    async (
      lang: string,
      title: string,
      author: string,
      publisher: string,
      pubdate: string,
      tags: string,
      formats: string[],
    ) => {
      if (!file) return;
      setSubmitting(true);
      setBanner(null);
      try {
        setJob(
          await createJob({ file, lang, title, author, publisher, pubdate, tags, formats }),
        );
      } catch (err) {
        setBanner(err instanceof Error ? err.message : "Upload failed");
      } finally {
        setSubmitting(false);
      }
    },
    [file],
  );

  const cancel = useCallback(async () => {
    if (!job) return;
    try {
      await cancelJob(job.id);
      setJob(await getJob(job.id));
    } catch {
      // job already finished or gone; next poll settles it
    }
  }, [job]);

  const reset = useCallback(() => {
    setJob(null);
    setFile(null);
    setBanner(null);
  }, []);

  const converting = job !== null && !TERMINAL.has(job.state);

  return (
    <main className="shell">
      <header className="masthead">
        <h1>
          pdf<span className="accent">→</span>ebook
        </h1>
        <p>Scanned PDF in, reflowable EPUB, MOBI &amp; AZW3 out.</p>
      </header>

      {banner && (
        <div className="banner" role="alert">
          {banner}
        </div>
      )}

      {!job && (
        <section className="card">
          <Dropzone file={file} onFile={setFile} disabled={submitting} />
          <OptionsForm
            languages={languages}
            file={file}
            submitting={submitting}
            onSubmit={submit}
          />
        </section>
      )}

      {job && converting && (
        <section className="card">
          <ProgressView job={job} onCancel={cancel} />
        </section>
      )}

      {job && !converting && (
        <section className="card">
          <ResultView job={job} onReset={reset} />
        </section>
      )}

      <footer className="foot">
        OCR of a full book takes 20–30 minutes. Keep this tab open — closing it
        won’t stop the job.
      </footer>
    </main>
  );
}
