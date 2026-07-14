#!/usr/bin/env bash
# Convert a scanned PDF into reflowable .epub/.mobi via OCR -> Markdown -> HTML.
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
META_ARGS=(--title "$TITLE" --language "$CALIBRE_LANG" --level1-toc "//h:h2" --use-auto-toc)
if [ -n "$AUTHOR" ]; then
  META_ARGS+=(--authors "$AUTHOR")
fi

echo "==> Building EPUB"
ebook-convert "$OUT_DIR/book.html" "$OUT_DIR/book.epub" "${META_ARGS[@]}"

echo "==> Building MOBI"
ebook-convert "$OUT_DIR/book.html" "$OUT_DIR/book.mobi" "${META_ARGS[@]}"

echo "==> Done: $OUT_DIR/book.epub, $OUT_DIR/book.mobi"
