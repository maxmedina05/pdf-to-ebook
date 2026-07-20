import { useEffect, useState } from "react";
import { probeMetadata } from "../api";
import type { Language } from "../types";

interface Props {
  languages: Language[];
  file: File | null;
  submitting: boolean;
  onSubmit: (
    lang: string,
    title: string,
    author: string,
    publisher: string,
    pubdate: string,
    tags: string,
    formats: string[],
  ) => void;
}

const FORMAT_OPTIONS = [
  { key: "epub", label: "EPUB" },
  { key: "mobi", label: "MOBI" },
  { key: "azw3", label: "AZW3" },
];

function titleFromFilename(name: string): string {
  return name
    .replace(/\.pdf$/i, "")
    .replace(/[-_]+/g, " ")
    .trim();
}

export default function OptionsForm({ languages, file, submitting, onSubmit }: Props) {
  const [lang, setLang] = useState("spa");
  const [title, setTitle] = useState("");
  const [author, setAuthor] = useState("");
  const [publisher, setPublisher] = useState("");
  const [pubdate, setPubdate] = useState("");
  const [tags, setTags] = useState("");
  const [touchedTitle, setTouchedTitle] = useState(false);
  const [authorSuggestions, setAuthorSuggestions] = useState<string[]>([]);
  const [probing, setProbing] = useState(false);
  const [formats, setFormats] = useState<string[]>(["epub", "azw3"]);

  function toggleFormat(key: string) {
    setFormats((prev) =>
      prev.includes(key) ? prev.filter((f) => f !== key) : [...prev, key],
    );
  }

  useEffect(() => {
    if (languages.length && !languages.some((l) => l.code === lang)) {
      setLang(languages[0].code);
    }
  }, [languages, lang]);

  useEffect(() => {
    if (file && !touchedTitle) setTitle(titleFromFilename(file.name));
    if (!file && !touchedTitle) setTitle("");
  }, [file, touchedTitle]);

  // Auto-detect metadata when a file is dropped. Suggestions only prefill
  // empty fields, so anything the user already typed is preserved.
  useEffect(() => {
    if (!file) {
      setAuthorSuggestions([]);
      return;
    }
    let cancelled = false;
    setProbing(true);
    probeMetadata(file, lang)
      .then((meta) => {
        if (cancelled) return;
        setAuthorSuggestions(meta.authors);
        setAuthor((cur) => cur || meta.authors[0] || "");
        setPublisher((cur) => cur || meta.publisher || "");
        setPubdate((cur) => cur || meta.year || "");
        setTags((cur) => cur || meta.subjects.join(", "));
        if (meta.title) setTitle((cur) => (touchedTitle ? cur : meta.title!));
      })
      .catch(() => {
        // detection is best-effort; leave the fields for manual entry
      })
      .finally(() => {
        if (!cancelled) setProbing(false);
      });
    return () => {
      cancelled = true;
    };
    // Re-probe only on a new file, not on every language tweak.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [file]);

  return (
    <form
      className="options"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(
          lang,
          title.trim(),
          author.trim(),
          publisher.trim(),
          pubdate.trim(),
          tags.trim(),
          formats,
        );
      }}
    >
      <div className="fields">
        <label>
          Language
          <select value={lang} onChange={(e) => setLang(e.target.value)}>
            {languages.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Title
          <input
            type="text"
            value={title}
            placeholder="Book title"
            onChange={(e) => {
              setTouchedTitle(true);
              setTitle(e.target.value);
            }}
          />
        </label>
        <label>
          Author <span className="optional">optional</span>
          <input
            type="text"
            value={author}
            placeholder={probing ? "Detecting…" : "Author name"}
            onChange={(e) => setAuthor(e.target.value)}
          />
        </label>
        {authorSuggestions.length > 0 && (
          <div className="suggestions">
            <span>Suggestions:</span>
            {authorSuggestions.map((name) => (
              <button
                key={name}
                type="button"
                className={`chip${name === author ? " chip-active" : ""}`}
                onClick={() => setAuthor(name)}
              >
                {name}
              </button>
            ))}
          </div>
        )}
        <label>
          Publisher <span className="optional">optional</span>
          <input
            type="text"
            value={publisher}
            placeholder="Publisher"
            onChange={(e) => setPublisher(e.target.value)}
          />
        </label>
        <label>
          Year <span className="optional">optional</span>
          <input
            type="text"
            value={pubdate}
            placeholder="Publication year"
            onChange={(e) => setPubdate(e.target.value)}
          />
        </label>
        <label>
          Tags <span className="optional">optional</span>
          <input
            type="text"
            value={tags}
            placeholder="Comma-separated"
            onChange={(e) => setTags(e.target.value)}
          />
        </label>
      </div>
      <div className="formats">
        <span>Formats</span>
        <div className="formats-options">
          {FORMAT_OPTIONS.map(({ key, label }) => (
            <label key={key} className="checkbox">
              <input
                type="checkbox"
                checked={formats.includes(key)}
                onChange={() => toggleFormat(key)}
              />
              {label}
            </label>
          ))}
        </div>
        {formats.length === 0 && (
          <span className="formats-error">Select at least one format</span>
        )}
      </div>
      <button
        type="submit"
        className="primary"
        disabled={!file || submitting || languages.length === 0 || formats.length === 0}
      >
        {submitting ? "Uploading…" : "Convert"}
      </button>
    </form>
  );
}
