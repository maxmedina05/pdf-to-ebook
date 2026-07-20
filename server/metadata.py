"""Best-effort metadata detection for an uploaded (usually scanned) PDF.

Three cheap signal sources, merged and ranked:

  1. pdfinfo   - embedded PDF metadata (Author/Title/Subject/Keywords).
  2. filename  - the "Title-Author.pdf" convention.
  3. OCR probe - OCR the first two pages (pdftoppm -> tesseract) and scrape
                 author candidates off the title page.

Scanned PDFs carry no embedded metadata and no text layer, so signals 2 and 3
do the real work; signal 1 is a bonus when a born-digital PDF is dropped in.
Everything here is a suggestion for the user to confirm, never authoritative.
"""

from __future__ import annotations

import asyncio
import re
import tempfile
from pathlib import Path

# "Por/By/De <Name>" on a title page -> strong author signal.
_BYLINE_RE = re.compile(
    r"^\s*(?:por|by|de)\s+([A-ZÁÉÍÓÚÑÜ][\wÁÉÍÓÚÑÜáéíóúñü'.-]+"
    r"(?:\s+[A-ZÁÉÍÓÚÑÜ][\wÁÉÍÓÚÑÜáéíóúñü'.-]+){0,3})\s*$",
    re.MULTILINE,
)
# A standalone Title-Case line of 2-4 words: plausible person name
# (e.g. a running header that repeats the author on every page).
_NAME_LINE_RE = re.compile(
    r"^[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü'.-]+(?:\s+[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü'.-]+){1,3}$"
)
# "<Name Name> nació / es escritor / (1940)": author-bio flap line.
_BIO_RE = re.compile(
    r"^\s*([A-ZÁÉÍÓÚÑÜ][a-záéíóúñü'.-]+(?:\s+[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü'.-]+){1,3})\s+"
    r"(?:naci[oó]|nace|es\s+(?:un[ao]?\s+)?(?:escritor|escritora|autor|autora|poeta|novelista)"
    r"|\(\d{4}\))",
    re.MULTILINE,
)
_YEAR_RE = re.compile(r"\b(1[4-9]\d{2}|20\d{2})\b")
_PUBLISHER_RE = re.compile(
    r"^.*\b(editorial|ediciones|colecci[oó]n|press|publish\w*|verlag|éditions|editions)\b.*$",
    re.IGNORECASE | re.MULTILINE,
)

PROBE_PAGES = 4  # cover / ad pages are common, so reach the bio + title page
PROBE_DPI = 200


async def _run(cmd: list[str]) -> str:
    """Run a command, returning its stdout ('' on any failure)."""
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        return ""
    out, _ = await proc.communicate()
    return out.decode(errors="replace") if proc.returncode == 0 else ""


async def _pdfinfo(pdf: Path) -> dict[str, str]:
    text = await _run(["pdfinfo", str(pdf)])
    info: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep and value.strip():
            info[key.strip()] = value.strip()
    return info


def _from_filename(filename: str) -> tuple[str | None, str | None]:
    """Parse the filename for a title and (maybe) an author.

    Only the "Title_words-Author_words" convention carries an author: the
    underscores join words, so a hyphen is a real title/author delimiter. A
    plain hyphen-slug like "el-libro-de-los-abrazos" uses hyphens as word
    separators and has no author part.
    """
    stem = Path(filename).stem
    if "_" in stem and "-" in stem:
        title_part, _, author_part = stem.rpartition("-")
        return (
            title_part.replace("_", " ").strip() or None,
            author_part.replace("_", " ").strip() or None,
        )
    return stem.replace("_", " ").replace("-", " ").strip() or None, None


async def _ocr_first_pages(pdf: Path, lang: str) -> str:
    """Rasterize the first pages and OCR them (scans have no text layer)."""
    with tempfile.TemporaryDirectory() as tmp:
        prefix = str(Path(tmp) / "page")
        await _run(
            [
                "pdftoppm", "-f", "1", "-l", str(PROBE_PAGES),
                "-r", str(PROBE_DPI), "-png",
                str(pdf), prefix,  # absolute prefix; pdftoppm writes page-NNN.png
            ]
        )
        pages = sorted(Path(tmp).glob("page*.png"))
        chunks = [await _run(["tesseract", str(png), "stdout", "-l", lang]) for png in pages]
    return "\n".join(chunks)


def _dedup(names: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for name in names:
        name = name.strip()
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            out.append(name)
    return out


def _rank_authors(text: str, filename_author: str | None, pdf_author: str | None) -> list[str]:
    """Merge author candidates, most trustworthy first."""
    bylines = [m.group(1).strip() for m in _BYLINE_RE.finditer(text)]
    bio_names = [m.group(1).strip() for m in _BIO_RE.finditer(text)]
    name_lines = [
        line.strip()
        for line in text.splitlines()
        if _NAME_LINE_RE.match(line.strip())
    ]
    strong = (
        bylines
        + bio_names
        + ([filename_author] if filename_author else [])
        + ([pdf_author] if pdf_author else [])
    )
    # Bare Title-Case lines catch ad copy and publisher names too, so only fall
    # back to them when no trustworthy signal (byline / bio / filename) exists.
    return _dedup(strong or name_lines)[:5]


def _find_publisher(text: str) -> str | None:
    match = _PUBLISHER_RE.search(text)
    return match.group(0).strip() if match else None


def _find_year(text: str, info: dict[str, str]) -> str | None:
    match = _YEAR_RE.search(text)
    if match:
        return match.group(1)
    for field in ("CreationDate", "ModDate"):
        m = _YEAR_RE.search(info.get(field, ""))
        if m:
            return m.group(1)
    return None


def _subjects(info: dict[str, str]) -> list[str]:
    raw = f"{info.get('Subject', '')} {info.get('Keywords', '')}"
    return _dedup(re.split(r"[;,]", raw))[:8]


async def probe(pdf: Path, filename: str, lang: str) -> dict:
    """Return best-effort metadata candidates for the frontend to prefill."""
    info = await _pdfinfo(pdf)
    fn_title, fn_author = _from_filename(filename)
    text = await _ocr_first_pages(pdf, lang)

    title = (info.get("Title") or "").strip() or fn_title
    if title:
        title = title[:1].upper() + title[1:]

    return {
        "authors": _rank_authors(text, fn_author, info.get("Author")),
        "title": title,
        "publisher": _find_publisher(text),
        "year": _find_year(text, info),
        "subjects": _subjects(info),
    }
