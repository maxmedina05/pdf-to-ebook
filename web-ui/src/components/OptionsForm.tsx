import { useEffect, useState } from "react";
import type { Language } from "../types";

interface Props {
  languages: Language[];
  file: File | null;
  submitting: boolean;
  onSubmit: (lang: string, title: string, author: string) => void;
}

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
        onSubmit(lang, title.trim(), author.trim());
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
      <button
        type="submit"
        className="primary"
        disabled={!file || submitting || languages.length === 0}
      >
        {submitting ? "Uploading…" : "Convert"}
      </button>
    </form>
  );
}
