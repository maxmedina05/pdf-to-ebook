export type JobState = "queued" | "running" | "done" | "error" | "cancelled";

export type StageState = "pending" | "running" | "done" | "error" | "cancelled";

export interface Job {
  id: string;
  state: JobState;
  stage: number;
  stages: StageState[];
  stage_names: string[];
  ocr_page: number | null;
  ocr_total: number | null;
  title: string;
  lang: string;
  iso_lang: string;
  author: string | null;
  slug: string;
  original_filename: string;
  log_tail: string[];
  error: string | null;
  files: string[];
}

export interface Language {
  code: string;
  iso: string;
  label: string;
}

export interface MetaCandidates {
  authors: string[];
  title: string | null;
  publisher: string | null;
  year: string | null;
  subjects: string[];
}
