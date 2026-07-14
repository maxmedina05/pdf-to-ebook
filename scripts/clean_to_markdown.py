#!/usr/bin/env python3
"""Extract OCR'd PDF text into cleaned, reflow-friendly Markdown.

Strips repeated running headers/footers and page numbers, de-hyphenates
words split across line/page breaks, and promotes CAPÍTULO/PARTE/CHAPTER
style lines to Markdown headings.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

CHAPTER_NUM_RE = re.compile(
    r"^(cap[ií]tulo|parte|libro|chapter)\s+"
    r"(primera?|segunda?|tercera?|cuarta?|quinta?|[ivxlcdm]+|\d+)\b",
    re.IGNORECASE,
)


def is_heading(para: str) -> bool:
    """A paragraph is a heading candidate if it's an explicit
    'CAPÍTULO/PARTE <number>' marker, or if it's a short, essentially
    all-caps standalone line (title-page style headings like PRÓLOGO...).
    Ordinary prose that merely starts with one of those words (very
    common in Spanish) must NOT match here."""
    if CHAPTER_NUM_RE.match(para):
        return True
    letters = [c for c in para if c.isalpha()]
    if not letters or len(para) > 200:
        return False
    upper_ratio = sum(c.isupper() for c in letters) / len(letters)
    return upper_ratio > 0.8
PAGE_NUMBER_RE = re.compile(r"^[\divxlcdm]{1,6}$", re.IGNORECASE)
HYPHEN_BREAK_RE = re.compile(r"(\w)-\n(\w)")


def extract_pages(pdf_path: Path) -> list[str]:
    result = subprocess.run(
        ["pdftotext", str(pdf_path), "-"],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.split("\f")


def normalize(line: str) -> str:
    return re.sub(r"\s+", " ", line.strip()).lower()


def find_boilerplate(pages: list[str], threshold: float = 0.3) -> set[str]:
    counts: dict[str, int] = {}
    nonblank_pages = 0
    for page in pages:
        lines = [l for l in page.splitlines() if l.strip()]
        if not lines:
            continue
        nonblank_pages += 1
        candidates = set(lines[:2] + lines[-2:])
        for line in candidates:
            key = normalize(line)
            if key:
                counts[key] = counts.get(key, 0) + 1
    if nonblank_pages == 0:
        return set()
    return {k for k, c in counts.items() if c / nonblank_pages >= threshold}


def strip_boilerplate(page: str, boilerplate: set[str]) -> str:
    kept = []
    for line in page.splitlines():
        key = normalize(line)
        if key in boilerplate or PAGE_NUMBER_RE.match(key):
            continue
        kept.append(line)
    return "\n".join(kept)


def dehyphenate(text: str) -> str:
    return HYPHEN_BREAK_RE.sub(r"\1\2", text)


def to_paragraphs(text: str) -> list[str]:
    blocks = re.split(r"\n\s*\n", text)
    paragraphs = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        collapsed = re.sub(r"\s*\n\s*", " ", block).strip()
        paragraphs.append(collapsed)
    return paragraphs


def merge_continuations(paragraphs: list[str]) -> list[str]:
    """Merge a paragraph into the previous one if it looks like a
    mid-sentence continuation split by a page break (previous paragraph
    doesn't end in sentence punctuation, this one starts lowercase)."""
    merged: list[str] = []
    for para in paragraphs:
        if (
            merged
            and not is_heading(para)
            and not merged[-1].endswith((".", "?", "!", ":", '"', "»"))
            and para[:1].islower()
        ):
            merged[-1] = merged[-1] + " " + para
        else:
            merged.append(para)
    return merged


def merge_adjacent_headings(paragraphs: list[str]) -> list[str]:
    """Old title pages often typeset one word/phrase per line; that
    becomes several consecutive heading paragraphs. Fold runs of
    consecutive heading candidates into a single heading line."""
    merged: list[str] = []
    for para in paragraphs:
        if merged and is_heading(para) and is_heading(merged[-1]):
            merged[-1] = merged[-1] + " " + para
        else:
            merged.append(para)
    return merged


def build_markdown(paragraphs: list[str], title: str) -> str:
    lines = [f"# {title}", ""]
    for para in paragraphs:
        if is_heading(para):
            lines.append(f"## {para}")
        else:
            lines.append(para)
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="OCR'd input PDF")
    parser.add_argument("markdown_out", type=Path, help="Output .md path")
    parser.add_argument("--title", default=None, help="Book title for the H1 heading")
    args = parser.parse_args()

    pages = extract_pages(args.pdf)
    boilerplate = find_boilerplate(pages)

    all_paragraphs: list[str] = []
    for page in pages:
        cleaned = strip_boilerplate(page, boilerplate)
        cleaned = dehyphenate(cleaned)
        all_paragraphs.extend(to_paragraphs(cleaned))

    all_paragraphs = merge_continuations(all_paragraphs)
    all_paragraphs = merge_adjacent_headings(all_paragraphs)

    title = args.title or args.pdf.stem.replace("_", " ").replace("-", " ")
    markdown = build_markdown(all_paragraphs, title)

    args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_out.write_text(markdown, encoding="utf-8")
    print(f"Wrote {len(all_paragraphs)} paragraphs to {args.markdown_out}", file=sys.stderr)


if __name__ == "__main__":
    main()
