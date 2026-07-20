import { useEffect, useState } from "react";
import type { Language } from "../types";

interface Props {
  languages: Language[];
  file: File | null;
  submitting: boolean;
  onSubmit: (lang: string, title: string, author: string, formats: string[]) => void;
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
  const [touchedTitle, setTouchedTitle] = useState(false);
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

  return (
    <form
      className="options"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(lang, title.trim(), author.trim(), formats);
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
            placeholder="Author name"
            onChange={(e) => setAuthor(e.target.value)}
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
