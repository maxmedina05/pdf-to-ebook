"""In-memory job registry and runner.

Single-user local app: one job at a time (OCR saturates all cores), no
persistence — a restart loses the running job and wipes old job dirs.
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from . import pipeline

TERMINAL = {"done", "error", "cancelled"}
KILL_GRACE_SECONDS = 5

# Finished job dirs are swept once older than this. HDD housekeeping for the pi:
# outputs stay available for a while, then the whole dir goes.
JOB_TTL_SECONDS = float(os.environ.get("JOB_TTL_HOURS", "168")) * 3600  # 168h = 1 week
SWEEP_INTERVAL_SECONDS = 3600  # hourly

# ocrmypdf -v1 log lines lead with the page number being processed
_OCR_PAGE_RE = re.compile(r"^\s*(\d+)\s")

_SLUG_RE = re.compile(r"[^A-Za-z0-9._-]+")


def slugify(filename: str) -> str:
    return _SLUG_RE.sub("-", Path(filename).stem).strip("-.") or "book"


def default_title(filename: str) -> str:
    return Path(filename).stem.replace("_", " ").replace("-", " ").strip() or "Untitled"


@dataclass
class Job:
    id: str
    original_filename: str
    slug: str
    title: str
    tesseract_lang: str
    iso_lang: str
    author: str | None
    publisher: str | None
    pubdate: str | None
    tags: str | None
    job_dir: Path
    state: str = "queued"
    stage: int = 1
    formats: list[str] = field(default_factory=lambda: list(pipeline.FORMATS))
    stage_names: list[str] = field(default_factory=list)
    stages: list[str] = field(default_factory=list)
    ocr_page: int | None = None
    ocr_total: int | None = None
    log_tail: deque[str] = field(default_factory=lambda: deque(maxlen=50))
    error: str | None = None
    created_at: float = field(default_factory=time.time)
    process: asyncio.subprocess.Process | None = None
    cancel_requested: bool = False
    task: asyncio.Task | None = None

    def __post_init__(self) -> None:
        self.stage_names = pipeline.stage_names(self.formats)
        self.stages = ["pending"] * len(self.stage_names)

    def to_dict(self) -> dict:
        files = []
        if self.state == "done":
            files = [
                name
                for name in ("book.epub", "book.mobi", "book.azw3", "book.md")
                if (self.job_dir / name).is_file()
            ]
        return {
            "id": self.id,
            "state": self.state,
            "stage": self.stage,
            "stages": list(self.stages),
            "stage_names": list(self.stage_names),
            "ocr_page": self.ocr_page,
            "ocr_total": self.ocr_total,
            "title": self.title,
            "lang": self.tesseract_lang,
            "iso_lang": self.iso_lang,
            "author": self.author,
            "slug": self.slug,
            "original_filename": self.original_filename,
            "log_tail": list(self.log_tail),
            "error": self.error,
            "files": files,
        }


jobs: dict[str, Job] = {}


def active_job() -> Job | None:
    for job in jobs.values():
        if job.state not in TERMINAL:
            return job
    return None


def wipe_job_dirs(data_dir: Path) -> None:
    jobs_dir = data_dir / "jobs"
    if jobs_dir.is_dir():
        for entry in jobs_dir.iterdir():
            shutil.rmtree(entry, ignore_errors=True)
    jobs_dir.mkdir(parents=True, exist_ok=True)


def create_job(
    data_dir: Path,
    original_filename: str,
    tesseract_lang: str,
    iso_lang: str,
    title: str | None,
    author: str | None,
    publisher: str | None,
    pubdate: str | None,
    tags: str | None,
    formats: list[str],
) -> Job:
    job_id = uuid.uuid4().hex[:12]
    job = Job(
        id=job_id,
        original_filename=original_filename,
        slug=slugify(original_filename),
        title=title or default_title(original_filename),
        tesseract_lang=tesseract_lang,
        iso_lang=iso_lang,
        author=author or None,
        publisher=publisher or None,
        pubdate=pubdate or None,
        tags=tags or None,
        job_dir=data_dir / "jobs" / job_id,
        formats=formats,
    )
    job.job_dir.mkdir(parents=True, exist_ok=True)
    jobs[job_id] = job
    return job


def start(job: Job) -> None:
    job.task = asyncio.create_task(_run(job))


async def _run(job: Job) -> None:
    job.state = "running"
    job.ocr_total = await pipeline.pdf_page_count(job.job_dir / "upload.pdf")

    commands = pipeline.stage_commands(
        job.job_dir, job.tesseract_lang, job.iso_lang, job.title, job.author,
        job.publisher, job.pubdate, job.tags, job.formats
    )

    for index, cmd in enumerate(commands):
        if job.cancel_requested:
            break
        job.stage = index + 1
        job.stages[index] = "running"
        job.log_tail.clear()

        def on_line(line: str, ocr_stage: bool = index == 0) -> None:
            job.log_tail.append(line)
            if ocr_stage and job.ocr_total:
                match = _OCR_PAGE_RE.match(line)
                if match:
                    page = int(match.group(1))
                    if page <= job.ocr_total:
                        job.ocr_page = max(job.ocr_page or 0, page)

        def on_start(proc: asyncio.subprocess.Process) -> None:
            job.process = proc

        try:
            returncode = await pipeline.run_stage(cmd, on_line, on_start)
        except OSError as exc:  # binary missing, etc.
            job.stages[index] = "error"
            job.error = f"{job.stage_names[index]} failed to start: {exc}"
            job.state = "error"
            return
        finally:
            job.process = None

        if job.cancel_requested:
            break

        if returncode != 0:
            job.stages[index] = "error"
            tail = "\n".join(list(job.log_tail)[-10:])
            job.error = (
                f"{job.stage_names[index]} exited with code {returncode}\n{tail}"
            )
            job.state = "error"
            return

        job.stages[index] = "done"

    if job.cancel_requested:
        job.stages = ["cancelled" if s in ("running", "pending") else s for s in job.stages]
        job.state = "cancelled"
        shutil.rmtree(job.job_dir, ignore_errors=True)
        return

    # Drop the OCR intermediate — it's the biggest file in the dir and useless
    # once the ebooks are built. Outputs and the source upload stay.
    (job.job_dir / "ocr.pdf").unlink(missing_ok=True)

    job.state = "done"


async def cancel(job: Job) -> None:
    if job.state in TERMINAL:
        return
    job.cancel_requested = True
    proc = job.process
    if proc and proc.returncode is None:
        proc.terminate()
        try:
            await asyncio.wait_for(proc.wait(), timeout=KILL_GRACE_SECONDS)
        except asyncio.TimeoutError:
            proc.kill()
    if job.task:
        try:
            await asyncio.wait_for(job.task, timeout=KILL_GRACE_SECONDS)
        except asyncio.TimeoutError:
            pass
        except Exception as exc:  # crashed job task — don't propagate to the caller
            if job.state not in TERMINAL:
                job.state = "error"
            if not job.error:
                job.error = f"job task crashed: {exc}"


async def sweep_old_jobs() -> None:
    """Background loop: delete finished job dirs older than JOB_TTL_SECONDS."""
    while True:
        await asyncio.sleep(SWEEP_INTERVAL_SECONDS)
        cutoff = time.time() - JOB_TTL_SECONDS
        for job_id, job in list(jobs.items()):
            if job.state in TERMINAL and job.created_at < cutoff:
                shutil.rmtree(job.job_dir, ignore_errors=True)
                del jobs[job_id]
