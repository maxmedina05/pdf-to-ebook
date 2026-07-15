"""The 5 conversion stages as async subprocesses.

Mirrors scripts/convert.sh stage-for-stage. Everything runs as a subprocess —
including the two python scripts — so execution, progress streaming, and
cancellation work identically for every stage.
"""

from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path
from typing import Awaitable, Callable

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"

STAGE_NAMES = ["OCR", "Extract Markdown", "Render HTML", "Build EPUB", "Build MOBI"]

_PAGES_RE = re.compile(r"^Pages:\s+(\d+)", re.MULTILINE)


def stage_commands(
    job_dir: Path,
    tesseract_lang: str,
    iso_lang: str,
    title: str,
    author: str | None,
) -> list[list[str]]:
    upload = job_dir / "upload.pdf"
    ocr = job_dir / "ocr.pdf"
    md = job_dir / "book.md"
    html = job_dir / "book.html"

    meta = [
        "--title", title,
        "--language", iso_lang,
        "--level1-toc", "//h:h2",
        "--use-auto-toc",
    ]
    if author:
        meta += ["--authors", author]

    return [
        [
            "ocrmypdf",
            "--language", tesseract_lang,
            "--deskew", "--clean", "--rotate-pages",
            "--output-type", "pdf",
            "--skip-text",
            str(upload), str(ocr),
        ],
        [sys.executable, str(SCRIPTS / "clean_to_markdown.py"), str(ocr), str(md), "--title", title],
        [sys.executable, str(SCRIPTS / "render_ebook.py"), str(md), str(html), "--lang", iso_lang],
        ["ebook-convert", str(html), str(job_dir / "book.epub"), *meta],
        ["ebook-convert", str(html), str(job_dir / "book.mobi"), *meta],
    ]


async def pdf_page_count(pdf: Path) -> int | None:
    try:
        proc = await asyncio.create_subprocess_exec(
            "pdfinfo", str(pdf),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        out, _ = await proc.communicate()
        match = _PAGES_RE.search(out.decode(errors="replace"))
        return int(match.group(1)) if match else None
    except OSError:
        return None


async def run_stage(
    cmd: list[str],
    on_line: Callable[[str], None],
    on_start: Callable[[asyncio.subprocess.Process], Awaitable[None] | None] | None = None,
) -> int:
    """Run one stage, streaming combined stdout+stderr line-by-line to on_line."""
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    if on_start:
        result = on_start(proc)
        if asyncio.iscoroutine(result):
            await result

    assert proc.stdout is not None
    async for raw in proc.stdout:
        line = raw.decode(errors="replace").rstrip()
        if line:
            on_line(line)

    return await proc.wait()
