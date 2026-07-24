# pdf-to-ebook

Turns scanned PDF books into reflowable `.epub`/`.mobi`/`.azw3` for the Kindle app.
Use it as a local web app (Docker or dev servers) or straight from the CLI.

Pipeline: OCR (`ocrmypdf`/Tesseract) → cleaned Markdown → HTML → `.epub`/`.mobi`/`.azw3` (`calibre`).
Going through Markdown instead of feeding the scanned PDF straight into calibre gives
control over de-hyphenation, running-header/page-number removal, and chapter/heading
detection — raw PDF-to-EPUB conversion of an OCR'd scan otherwise keeps that junk inline.

## Web app (Docker)

```bash
docker compose up --build
```

Open http://127.0.0.1:8002 — drop in a PDF, pick the language, optionally set
title/author, choose which output formats to build (checkboxes for EPUB, MOBI,
AZW3 — EPUB and AZW3 are checked by default, at least one is required), and
download the selected format(s) when the stage checklist finishes. Only the
formats you picked are built, so the stage checklist and the download list
vary from run to run. Outputs also land on the host under `data/jobs/<job-id>/`.

Notes:

- The image is ~2.5–3 GB (calibre drags in Qt). First build takes a while.
- One conversion runs at a time; submitting a second returns "a job is already
  running". OCR uses all cores — give Docker ≥4 CPUs / 4 GB for comfort.
- Jobs are in-memory only: restarting the container clears `data/jobs/` and
  loses a running job. Download (or copy from `data/jobs/`) anything you want
  to keep.
- Disk housekeeping: the large `ocr.pdf` intermediate is deleted as soon as a
  job finishes, and finished job dirs are auto-swept once older than
  `JOB_TTL_HOURS` (default `168` = 1 week; set it in `docker-compose.yml`).
- Host binding is set by `LAN_BIND_IP` (from a git-ignored `.env`, default
  `0.0.0.0` = all interfaces). The app has **no auth** — only expose it on a
  trusted LAN.

## Deploy to a Raspberry Pi

`deploy.sh` pushes the app to a pi (or any Docker host) and keeps it running.
It is idempotent — the first run deploys, later runs update. Config lives in a
git-ignored `.env`:

```bash
cp .env.example .env      # then fill it in:
#   DEPLOY_HOST   ssh-config alias or user@ip of the pi
#   DEPLOY_DIR    where the app lives on the pi, e.g. /opt/pdf-to-ebook
#   LAN_BIND_IP   IP the app binds to on the pi (0.0.0.0 = all interfaces)
./deploy.sh
```

It rsyncs the source (excluding data/build artifacts), ensures the bind-mounted
`data/` dir is owned by the container's `app` user (uid 1000), then runs
`docker compose up -d --build` on the pi. Requires Docker + `docker compose` on
the pi and key-based ssh access via `DEPLOY_HOST`. Re-run `./deploy.sh` any time
to ship an update. `restart: unless-stopped` keeps the container up across
reboots.

## Web app (local dev)

Backend (needs the CLI requirements below installed, plus Python deps):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn server.main:app --reload --port 8000
```

Frontend with hot reload (proxies `/api` to :8000):

```bash
npm --prefix web-ui install
npm --prefix web-ui run dev     # http://localhost:5173
```

The server invokes the same `scripts/` as the CLI; it also fixes two CLI
quirks in its own layer: calibre gets a real ISO 639-1 code (`spa` → `es`,
not `sp`), and each job gets its own directory so same-named uploads can't
overwrite each other.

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
- `author` — optional, sets the EPUB/MOBI/AZW3 author metadata

Output lands in `output/<file-slug>/`:

| file        | what it is                                              |
|-------------|----------------------------------------------------------|
| `ocr.pdf`   | original scan with an OCR text layer (deskewed, cleaned) |
| `book.md`   | extracted, cleaned Markdown — inspect/edit this if a book needs manual touch-up |
| `book.html` | rendered from `book.md`, feeds into calibre              |
| `book.epub` | final reflowable EPUB                                    |
| `book.mobi` | final reflowable MOBI, for the Kindle app                 |
| `book.azw3` | final reflowable AZW3, for the Kindle app                 |

`scripts/convert.sh` always builds all three formats. The web app instead lets
you pick a subset via the Formats checkboxes, so `book.epub`/`book.mobi`/`book.azw3`
are each produced only if that format was selected for the job — the stage
checklist and the downloadable files reflect whichever subset you chose.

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
illustrations, blackletter type) and hand-edit before re-running the HTML/epub/mobi/azw3
steps:

```bash
/usr/bin/python3 scripts/render_ebook.py output/<slug>/book.md output/<slug>/book.html --lang <lang>
ebook-convert output/<slug>/book.html output/<slug>/book.epub --title "..." --authors "..." --language <lang> --level1-toc "//h:h2" --use-auto-toc
ebook-convert output/<slug>/book.html output/<slug>/book.mobi --title "..." --authors "..." --language <lang> --level1-toc "//h:h2" --use-auto-toc
ebook-convert output/<slug>/book.html output/<slug>/book.azw3 --title "..." --authors "..." --language <lang> --level1-toc "//h:h2" --use-auto-toc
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
