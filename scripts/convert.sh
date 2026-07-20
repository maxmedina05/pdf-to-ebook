#!/usr/bin/env bash
# Convert a scanned PDF into reflowable .epub/.mobi/.azw3 via OCR -> Markdown -> HTML.
#
# Usage: scripts/convert.sh books/<file>.pdf [lang] [author]
#   lang   tesseract/calibre language code, default: spa
#   author optional author metadata string

set -euo pipefail

PDF="${1:?Usage: convert.sh <path-to-pdf> [lang] [author]}"
LANG_CODE="${2:-spa}"
AUTHOR="${3:-}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SLUG="$(basename "$PDF" .pdf)"
OUT_DIR="$ROOT/output/$SLUG"
mkdir -p "$OUT_DIR"

echo "==> OCR: $PDF"
ocrmypdf --language "$LANG_CODE" --deskew --clean --rotate-pages \
  --output-type pdf --skip-text \
  "$PDF" "$OUT_DIR/ocr.pdf"

echo "==> Extracting + cleaning text to Markdown"
python3 "$ROOT/scripts/clean_to_markdown.py" "$OUT_DIR/ocr.pdf" "$OUT_DIR/book.md"

echo "==> Rendering Markdown to HTML"
CALIBRE_LANG="${LANG_CODE:0:2}"
# markdown-it-py lives under the system python3, not the pyenv shim
/usr/bin/python3 "$ROOT/scripts/render_ebook.py" "$OUT_DIR/book.md" "$OUT_DIR/book.html" --lang "$CALIBRE_LANG"

TITLE="$(head -1 "$OUT_DIR/book.md" | sed 's/^# //')"
# Full meta drives TOC generation from the HTML headings.
META_ARGS=(--title "$TITLE" --language "$CALIBRE_LANG" --level1-toc "//h:h2" --use-auto-toc)
# Base meta for repacking the finished EPUB (its TOC is already embedded).
# --change-justification=left: KF8/AZW3 layers its own justification +
# hyphenation over the CSS and stalls the Kindle app on long OCR paragraphs.
BASE_META=(--title "$TITLE" --language "$CALIBRE_LANG" --change-justification left)
if [ -n "$AUTHOR" ]; then
  META_ARGS+=(--authors "$AUTHOR")
  BASE_META+=(--authors "$AUTHOR")
fi

echo "==> Building EPUB"
ebook-convert "$OUT_DIR/book.html" "$OUT_DIR/book.epub" "${META_ARGS[@]}"

echo "==> Building MOBI"
ebook-convert "$OUT_DIR/book.html" "$OUT_DIR/book.mobi" "${META_ARGS[@]}"

# AZW3 (KF8) is derived from the EPUB, not the HTML: building it straight from
# HTML with both --use-auto-toc and --level1-toc yields a malformed NCX that
# freezes the Kindle app. The EPUB carries a single clean TOC.
echo "==> Building AZW3"
ebook-convert "$OUT_DIR/book.epub" "$OUT_DIR/book.azw3" "${BASE_META[@]}"

echo "==> Done: $OUT_DIR/book.epub, $OUT_DIR/book.mobi, $OUT_DIR/book.azw3"
