"""FastAPI app: 6 endpoints + static SPA."""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import jobs, langs, metadata, pipeline

DATA_DIR = Path(os.environ.get("DATA_DIR", "data")).resolve()
WEB_DIST = Path(__file__).resolve().parent.parent / "web-ui" / "dist"

DOWNLOADABLE = {"book.epub", "book.mobi", "book.azw3", "book.md"}

app = FastAPI(title="pdf-to-ebook")


@app.on_event("startup")
async def startup() -> None:
    jobs.wipe_job_dirs(DATA_DIR)
    asyncio.create_task(jobs.sweep_old_jobs())


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/languages")
def languages() -> list[dict[str, str]]:
    return langs.installed_languages()


@app.post("/api/probe")
async def probe_metadata(
    file: UploadFile,
    lang: str = Form("spa"),
) -> dict:
    """Best-effort metadata suggestions for a freshly dropped PDF."""
    if langs.iso_for(lang) is None:
        lang = "spa"
    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        magic = await file.read(5)
        if magic[:5] != b"%PDF-":
            raise HTTPException(400, "Not a PDF file")
        tmp.write(magic)
        while chunk := await file.read(1 << 20):
            tmp.write(chunk)
        tmp.flush()
        return await metadata.probe(Path(tmp.name), file.filename or "book.pdf", lang)


@app.post("/api/jobs", status_code=201)
async def create_job(
    file: UploadFile,
    lang: str = Form(...),
    title: str | None = Form(None),
    author: str | None = Form(None),
    publisher: str | None = Form(None),
    pubdate: str | None = Form(None),
    tags: str | None = Form(None),
    formats: str = Form(...),
) -> dict:
    iso = langs.iso_for(lang)
    if iso is None:
        raise HTTPException(400, f"Unsupported language: {lang!r}")
    if jobs.active_job() is not None:
        raise HTTPException(409, "A job is already running")

    requested = {f.strip().lower() for f in formats.split(",") if f.strip()}
    selected = [f for f in pipeline.FORMATS if f in requested]
    if not selected:
        raise HTTPException(400, "Select at least one output format")

    magic = await file.read(5)
    if magic[:5] != b"%PDF-":
        raise HTTPException(400, "Not a PDF file")

    job = jobs.create_job(
        DATA_DIR,
        original_filename=file.filename or "book.pdf",
        tesseract_lang=lang,
        iso_lang=iso,
        title=(title or "").strip() or None,
        author=(author or "").strip() or None,
        publisher=(publisher or "").strip() or None,
        pubdate=(pubdate or "").strip() or None,
        tags=(tags or "").strip() or None,
        formats=selected,
    )
    with (job.job_dir / "upload.pdf").open("wb") as out:
        out.write(magic)
        while chunk := await file.read(1 << 20):
            out.write(chunk)

    jobs.start(job)
    return job.to_dict()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    job = jobs.jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Unknown job")
    return job.to_dict()


@app.delete("/api/jobs/{job_id}", status_code=204)
async def cancel_job(job_id: str) -> None:
    job = jobs.jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Unknown job")
    await jobs.cancel(job)


@app.get("/api/jobs/{job_id}/files/{name}")
def download(job_id: str, name: str) -> FileResponse:
    job = jobs.jobs.get(job_id)
    if job is None or name not in DOWNLOADABLE:
        raise HTTPException(404, "Not found")
    if job.state != "done":
        raise HTTPException(409, "Job is not finished")
    path = job.job_dir / name
    if not path.is_file():
        raise HTTPException(404, "Not found")
    return FileResponse(
        path,
        filename=f"{job.slug}{Path(name).suffix}",
        media_type="application/octet-stream",
    )


if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="spa")
