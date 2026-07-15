# ---- web: build the frontend ---------------------------------------------
FROM node:20-bookworm-slim AS web
WORKDIR /web-ui
COPY web-ui/package.json web-ui/package-lock.json ./
RUN npm ci
COPY web-ui/ ./
RUN npm run build

# ---- runtime ---------------------------------------------------------------
FROM python:3.12-slim-bookworm AS runtime

# tesseract + lang packs and ghostscript/unpaper/pngquant are ocrmypdf's
# native deps (ocrmypdf itself comes from pip); poppler-utils provides
# pdftotext/pdfinfo; calibre provides ebook-convert (drags Qt — the image
# lands around 2.5-3 GB, the price of ebook-convert).
RUN apt-get update && apt-get install -y --no-install-recommends \
      tesseract-ocr \
      tesseract-ocr-spa tesseract-ocr-eng tesseract-ocr-fra \
      tesseract-ocr-por tesseract-ocr-deu tesseract-ocr-ita \
      ghostscript unpaper pngquant \
      poppler-utils \
      calibre \
      curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

WORKDIR /app
COPY server/ server/
COPY scripts/ scripts/
COPY --from=web /web-ui/dist web-ui/dist

RUN useradd -m -u 1000 app && mkdir -p /data && chown app:app /data
USER app

ENV DATA_DIR=/data
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
  CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8000"]
