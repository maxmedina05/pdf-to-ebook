#!/usr/bin/env python3
"""Render a Markdown book file to a single self-contained HTML file
suitable for calibre's ebook-convert (which auto-detects <h1>/<h2>
headings for the table of contents)."""
import argparse
from pathlib import Path

from markdown_it import MarkdownIt

TEMPLATE = """<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
body {{ font-family: serif; line-height: 1.4; margin: 2em auto; max-width: 40em; }}
h1, h2 {{ page-break-before: always; }}
p {{ text-align: justify; text-indent: 1.5em; margin: 0 0 0.4em 0; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markdown_in", type=Path)
    parser.add_argument("html_out", type=Path)
    parser.add_argument("--lang", default="es")
    args = parser.parse_args()

    text = args.markdown_in.read_text(encoding="utf-8")
    title = text.splitlines()[0].lstrip("#").strip() if text.startswith("#") else args.markdown_in.stem

    md = MarkdownIt("commonmark")
    body_html = md.render(text)

    html = TEMPLATE.format(lang=args.lang, title=title, body=body_html)
    args.html_out.parent.mkdir(parents=True, exist_ok=True)
    args.html_out.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
