"""Language handling.

Tesseract wants 3-letter codes (spa); calibre and the HTML lang attribute want
ISO 639-1 (es). convert.sh derives the latter by truncating the former, which
produces invalid codes (spa -> sp) — this map is the fix.
"""

from __future__ import annotations

import subprocess
from functools import lru_cache

# tesseract code -> (ISO 639-1, display label)
LANGS: dict[str, tuple[str, str]] = {
    "spa": ("es", "Spanish"),
    "eng": ("en", "English"),
    "fra": ("fr", "French"),
    "por": ("pt", "Portuguese"),
    "deu": ("de", "German"),
    "ita": ("it", "Italian"),
}


@lru_cache(maxsize=1)
def installed_languages() -> list[dict[str, str]]:
    """Languages from LANGS whose tesseract pack is actually installed.

    Falls back to the full map if tesseract isn't available (e.g. frontend-only
    dev), so the UI still renders.
    """
    try:
        out = subprocess.run(
            ["tesseract", "--list-langs"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout
        available = {line.strip() for line in out.splitlines()}
    except (OSError, subprocess.SubprocessError):
        available = set(LANGS)

    return [
        {"code": code, "iso": iso, "label": label}
        for code, (iso, label) in LANGS.items()
        if code in available
    ]


def iso_for(tesseract_code: str) -> str | None:
    entry = LANGS.get(tesseract_code)
    return entry[0] if entry else None
