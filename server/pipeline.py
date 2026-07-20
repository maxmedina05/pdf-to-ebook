"""The conversion stages as async subprocesses.

Mirrors scripts/convert.sh stage-for-stage. Everything runs as a subprocess —
including the two python scripts — so execution, progress streaming, and
cancellation work identically for every stage. The first 3 stages always run;
the remaining build stages depend on which ebook formats were selected.
"""

from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path
from typing import Awaitable, Callable

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"

BASE_STAGE_NAMES = ["OCR", "Extract Markdown", "Render HTML"]
FORMATS = ["epub", "mobi", "azw3"]

_PAGES_RE = re.compile(r"^Pages:\s+(\d+)", re.MULTILINE)


def _build_order(formats: list[str]) -> list[str]:
    """Formats to build, in dependency order.

    AZW3 (KF8) is repacked from the EPUB rather than built from the HTML —
    building it straight from HTML with the auto-TOC flags yields a malformed
    NCX that freezes the Kindle app. So an EPUB is always built first when AZW3
    is requested, even if the user did not select EPUB as an output.
    """
    ordered = [f for f in FORMATS if f in formats]
    if "azw3" in ordered and "epub" not in ordered:
        ordered = ["epub"] + ordered
    return ordered


def stage_names(formats: list[str]) -> list[str]:
    return BASE_STAGE_NAMES + [f"Build {f.upper()}" for f in _build_order(formats)]


def stage_commands(
    job_dir: Path,
    tesseract_lang: str,
    iso_lang: str,
    title: str,
    author: str | None,
    publisher: str | None,
    pubdate: str | None,
    tags: str | None,
    formats: list[str],
) -> list[list[str]]:
    upload = job_dir / "upload.pdf"
    ocr = job_dir / "ocr.pdf"
    md = job_dir / "book.md"
    html = job_dir / "book.html"

    epub = job_dir / "book.epub"

    # Full meta drives TOC generation from the HTML headings.
    meta = [
        "--title", title,
        "--language", iso_lang,
        "--level1-toc", "//h:h2",
        "--use-auto-toc",
    ]
    # Base meta for repacking the finished EPUB (its TOC is already embedded).
    # Force left alignment: KF8/AZW3 applies its own justification + hyphenation
    # on top of the CSS, which stalls the Kindle app's layout engine on this
    # book's long OCR paragraphs. MOBI (KF7) skips that path, so it is untouched.
    base_meta = ["--title", title, "--language", iso_lang, "--change-justification", "left"]
    if author:
        meta += ["--authors", author]
        base_meta += ["--authors", author]
    # Extra metadata rides on the HTML build; the EPUB-derived AZW3 inherits it.
    if publisher:
        meta += ["--publisher", publisher]
    if pubdate:
        meta += ["--pubdate", pubdate]
    if tags:
        meta += ["--tags", tags]

    def build_cmd(fmt: str) -> list[str]:
        # AZW3 is repacked from the EPUB; every other format is built from HTML.
        if fmt == "azw3":
            return ["ebook-convert", str(epub), str(job_dir / "book.azw3"), *base_meta]
        return ["ebook-convert", str(html), str(job_dir / f"book.{fmt}"), *meta]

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
        *(build_cmd(fmt) for fmt in _build_order(formats)),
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
