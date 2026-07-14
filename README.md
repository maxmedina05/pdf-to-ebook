# book-library

Turns scanned PDF books into reflowable `.epub`/`.mobi` for the Kindle app.

Pipeline: OCR (`ocrmypdf`/Tesseract) → cleaned Markdown → HTML → `.epub`/`.mobi` (`calibre`).
Going through Markdown instead of feeding the scanned PDF straight into calibre gives
control over de-hyphenation, running-header/page-number removal, and chapter/heading
detection — raw PDF-to-EPUB conversion of an OCR'd scan otherwise keeps that junk inline.

## Requirements

- `tesseract-ocr` + a language pack for the book's language (e.g. `tesseract-ocr-spa`)
- `ocrmypdf`
- `calibre` (for `ebook-convert` / `ebook-meta`)
- Python 3 with `markdown-it-py` (`pip install markdown-it-py` if not already present)
- `poppler-utils` (`pdftotext`) — usually preinstalled

```bash
sudo apt-get install tesseract-ocr tesseract-ocr-<lang> ocrmypdf calibre
```

## Usage

Drop the source PDF in `books/`, then:

```bash
./scripts/convert.sh books/<file>.pdf [lang] [author]
```

- `lang` — Tesseract/calibre language code, default `spa` (e.g. `eng`, `fra`, `por`)
- `author` — optional, sets the EPUB/MOBI author metadata

Output lands in `output/<file-slug>/`:

| file        | what it is                                              |
|-------------|----------------------------------------------------------|
| `ocr.pdf`   | original scan with an OCR text layer (deskewed, cleaned) |
| `book.md`   | extracted, cleaned Markdown — inspect/edit this if a book needs manual touch-up |
| `book.html` | rendered from `book.md`, feeds into calibre              |
| `book.epub` | final reflowable EPUB                                    |
| `book.mobi` | final reflowable MOBI, for the Kindle app                 |

A full run on a ~200-page scan takes roughly 20-30 minutes, almost all of it OCR.

## How the Markdown cleanup works (`scripts/clean_to_markdown.py`)

- Detects running headers/footers by frequency across pages and strips them, along
  with bare page-number lines.
- De-hyphenates words split across a line/page break.
- Merges paragraphs that got split across a page boundary (previous paragraph doesn't
  end in sentence punctuation and the next starts lowercase).
- Promotes lines to `##` headings only when they're an explicit `CAPÍTULO/PARTE <n>`
  marker or a short, essentially all-caps standalone line — not just any paragraph that
  starts with a common word like "parte". Consecutive heading lines (title pages
  typeset one word per line) get merged into one heading.

This is a heuristic, not a layout parser — it won't be perfect on every scan. Residual
OCR letter-swaps (e.g. Tesseract misreading old typefaces) aren't something this script
can fix; check `book.md` for a given book if the source is unusual (columns, heavy
illustrations, blackletter type) and hand-edit before re-running the HTML/epub/mobi
steps:

```bash
/usr/bin/python3 scripts/render_ebook.py output/<slug>/book.md output/<slug>/book.html --lang <lang>
ebook-convert output/<slug>/book.html output/<slug>/book.epub --title "..." --authors "..." --language <lang> --level1-toc "//h:h2" --use-auto-toc
ebook-convert output/<slug>/book.html output/<slug>/book.mobi --title "..." --authors "..." --language <lang> --level1-toc "//h:h2" --use-auto-toc
```

That skips the ~20-minute OCR pass and only re-runs the fast steps.

## Known limitations

- Critical/scholarly editions with front matter (introductions, footnotes) get OCR'd
  and included like any other page — there's no automatic detection of "this is the
  editor's essay, not the primary text."
- Heading detection is heuristic; books without clear `CAPÍTULO`/all-caps section
  markers will come out as one long flowing text with no chapter breaks.
- Illustration/caption-heavy pages tend to produce OCR garbage, occasionally picked up
  as a spurious heading.
