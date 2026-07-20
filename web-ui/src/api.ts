import type { Job, Language, MetaCandidates } from "./types";

async function check(res: Response): Promise<Response> {
  if (res.ok) return res;
  let detail = res.statusText;
  try {
    const body = await res.json();
    if (typeof body.detail === "string") detail = body.detail;
  } catch {
    // non-JSON error body; keep statusText
  }
  throw new Error(detail);
}

export async function getLanguages(): Promise<Language[]> {
  const res = await check(await fetch("/api/languages"));
  return res.json();
}

export async function probeMetadata(file: File, lang: string): Promise<MetaCandidates> {
  const form = new FormData();
  form.append("file", file);
  form.append("lang", lang);
  const res = await check(await fetch("/api/probe", { method: "POST", body: form }));
  return res.json();
}

export interface CreateJobInput {
  file: File;
  lang: string;
  title?: string;
  author?: string;
  publisher?: string;
  pubdate?: string;
  tags?: string;
  formats: string[];
}

export async function createJob(input: CreateJobInput): Promise<Job> {
  const form = new FormData();
  form.append("file", input.file);
  form.append("lang", input.lang);
  if (input.title) form.append("title", input.title);
  if (input.author) form.append("author", input.author);
  if (input.publisher) form.append("publisher", input.publisher);
  if (input.pubdate) form.append("pubdate", input.pubdate);
  if (input.tags) form.append("tags", input.tags);
  form.append("formats", input.formats.join(","));
  const res = await check(await fetch("/api/jobs", { method: "POST", body: form }));
  return res.json();
}

export async function getJob(id: string): Promise<Job> {
  const res = await check(await fetch(`/api/jobs/${id}`));
  return res.json();
}

export async function cancelJob(id: string): Promise<void> {
  await check(await fetch(`/api/jobs/${id}`, { method: "DELETE" }));
}

export function fileUrl(id: string, name: string): string {
  return `/api/jobs/${id}/files/${name}`;
}
