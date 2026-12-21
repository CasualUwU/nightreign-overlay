"""Optional text readers for game languages the built-in reader handles less well.

The app ships one reader (PP-OCRv6) for Chinese, Japanese and the Latin-script languages, and
uses it for every language. For Korean, Russian, Thai and Arabic the player may download a
dedicated reader (about 10 MB each) from the RapidOCR project, only when they click Download
in the settings. Each file is checked against its published SHA-256 before it is used, and can
be deleted again; the app then goes back to the built-in reader.
"""
import hashlib
import logging
import os
import urllib.request

from . import paths

log = logging.getLogger(__name__)

_BASE = "https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/rec/"
# game language -> (file name, SHA-256); the names are those ocr.RAPID_MODELS looks for
MODELS = {
    "ko": ("korean_PP-OCRv5_rec_mobile.onnx", "cd6e2ea50f6943ca7271eb8c56a877a5a90720b7047fe9c41a2e541a25773c9b"),
    "ru": ("cyrillic_PP-OCRv5_rec_mobile.onnx", "90f761b4bfcce0c8c561c0cb5c887b0971d3ec01c32164bdf7374a35b0982711"),
    "th": ("th_PP-OCRv5_rec_mobile.onnx", "de541dd83161c241ff426f7ecfd602a0ba77d686cf3ab9a6c255ea82fd08006e"),
    "ar": ("arabic_PP-OCRv5_rec_mobile.onnx", "c1192e632d0baa9146ae5b756a0e635e3dc63c1733737ebfd1629e87144e9295"),
}
SOURCE = "modelscope.cn (RapidAI / RapidOCR)"

class _Changes:
    """Counts downloads and deletes: readers made before a change are rebuilt."""

    def __init__(self):
        self.generation = 0

    def bump(self):
        self.generation += 1


changes = _Changes()


class Cancelled(Exception):
    pass


def path(lang):
    return paths.model_dir() / MODELS[lang][0]


def installed(lang):
    p = path(lang)
    return p.exists() and p.stat().st_size > 0


def size_mb(lang):
    return path(lang).stat().st_size / 2 ** 20 if installed(lang) else 0.0


def download(lang, progress=None, cancelled=lambda: False):
    """Download and check one reader. progress(done_bytes, total_bytes or 0). Raises on failure."""
    name, sha = MODELS[lang]
    dst = path(lang)
    part = dst.with_suffix(".part")
    h = hashlib.sha256()
    req = urllib.request.Request(_BASE + name, headers={"User-Agent": "NightreignOverlay"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r, open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while True:
                if cancelled():
                    raise Cancelled()
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if done > 64 * 2 ** 20:
                    raise IOError("the file is far bigger than expected")
                if progress:
                    progress(done, total)
        if h.hexdigest() != sha:
            raise IOError("the downloaded file failed its check (SHA-256 mismatch)")
        os.replace(part, dst)
    finally:
        if part.exists():
            part.unlink()
    changes.bump()
    log.info("downloaded reader for %s (%.1f MB)", lang, dst.stat().st_size / 2 ** 20)


def delete(lang):
    p = path(lang)
    if p.exists():
        p.unlink()
    changes.bump()
    log.info("deleted reader for %s", lang)
