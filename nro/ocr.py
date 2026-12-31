"""Text recognition back-ends.

RapidOcr (default): PaddleOCR models run by onnxruntime. The PP-OCRv6 model ships inside the app
and reads Chinese, Japanese and the Latin-script languages (English, French, German, Italian,
Spanish, Portuguese, Polish); it is used for every language. Korean, Russian, Thai and Arabic can
use their own reader once the player downloads it in the settings (extra_models.py); the app
itself never downloads anything.

read(bgr_array, lang, full=False) -> list of {'text','x','y','w','h'}
"""
import logging
import re
import shutil
import threading

import numpy as np

from . import extra_models, paths

log = logging.getLogger(__name__)

# game language -> RapidOCR (lang_type, ocr_version, model_type) candidates, best first.
# The general "ch" model reads Simplified + Traditional Chinese, Japanese and English.
_CH = [("ch", "PP-OCRv6", "small"), ("ch", "PP-OCRv5", "mobile")]
RAPID_MODELS = {
    "en": _CH, "zh-TW": _CH, "zh-CN": _CH, "ja": _CH,
    "ko": [("korean", "PP-OCRv5", "mobile"), ("korean", "PP-OCRv4", "mobile")],
    "ru": [("cyrillic", "PP-OCRv5", "mobile")],
    "th": [("th", "PP-OCRv5", "mobile")],
    "ar": [("arabic", "PP-OCRv5", "mobile"), ("arabic", "PP-OCRv4", "mobile")],
}
_LATIN = _CH  # PP-OCRv6 reads the Latin-script game languages (360 test names: 359 right, 1 twin name)


def _model_file(lt, ver, mt):
    """The file name RapidOCR gives a recogniser model (the last part of its download address)."""
    return "PP-OCRv6_rec_small.onnx" if ver == "PP-OCRv6" else f"{lt}_{ver}_rec_{mt}.onnx"


def clean(text, lang):
    """Kana in a read of a non-Japanese game is the reader's noise (it knows several scripts)."""
    return text if (lang or "").startswith("ja") else re.sub(r"[\u3040-\u30ff\uff66-\uff9f]+", "", text)


class OcrError(RuntimeError):
    pass


class RapidOcr:
    """Box reads skip text detection: bright text pixels are found directly, each
    text row is cropped tight and only the recogniser runs (~5-15 ms)."""

    name = "rapidocr"

    def __init__(self, threads=2, bright=150):
        self.threads, self.bright = threads, bright
        self.engines = {}
        self.lock = threading.Lock()
        self._gen = extra_models.changes.generation

    @staticmethod
    def _seed_models():
        """Copy models bundled with the app into the model folder (no download needed)."""
        bundled = paths.RES / "models"
        if bundled.is_dir():
            for f in bundled.glob("*.onnx"):
                dst = paths.model_dir() / f.name
                if not dst.exists() or dst.stat().st_size != f.stat().st_size:
                    shutil.copyfile(f, dst)

    def engine(self, lang):
        if self._gen != extra_models.changes.generation:  # a reader was downloaded or deleted
            self.engines.clear()
            self._gen = extra_models.changes.generation
        if lang in self.engines:
            return self.engines[lang]
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
        self._seed_models()
        last = None
        for lt, ver, mt in RAPID_MODELS.get(lang, _LATIN) + _CH:
            if not (paths.model_dir() / _model_file(lt, ver, mt)).exists():
                continue  # bundled or downloaded by the player only: RapidOCR would download a missing one
            try:
                eng = RapidOCR(params={
                    "Global.model_root_dir": str(paths.model_dir()), "Global.log_level": "error",
                    "Rec.lang_type": LangRec(lt), "Rec.ocr_version": OCRVersion(ver), "Rec.model_type": ModelType(mt),
                    "Det.limit_type": "max", "Det.limit_side_len": 1280,
                    "EngineConfig.onnxruntime.intra_op_num_threads": self.threads,
                    "EngineConfig.onnxruntime.inter_op_num_threads": 1})
                eng(np.zeros((32, 96, 3), np.uint8), use_det=False, use_cls=False, use_rec=True)
                self.engines[lang] = eng
                log.info("OCR model for %s: %s %s %s", lang, lt, ver, mt)
                return eng
            except Exception as e:  # not offered for this language/version
                last = e
        raise OcrError(f"No text-recognition model could be loaded for '{lang}': {last}")

    def _rows(self, a):
        mask = a.max(axis=2) >= self.bright
        has = mask.sum(axis=1) >= 2
        rows, start = [], None
        for y, v in enumerate(np.append(has, False)):
            if v and start is None:
                start = y
            elif not v and start is not None:
                if y - start >= 6:
                    rows.append((start, y))
                start = None
        merged = []
        for r in rows:  # rejoin rows split by accents/dots
            if merged and r[0] - merged[-1][1] <= 3:
                merged[-1] = (merged[-1][0], r[1])
            else:
                merged.append(r)
        return merged, mask

    def read(self, a, lang="en", full=False, icon=False):
        with self.lock:
            eng = self.engine(lang)
            lines = []
            if full:
                # use_det must be explicit: RapidOCR keeps the last call's setting
                r = eng(a, use_det=True, use_cls=False, use_rec=True)
                boxes = getattr(r, "boxes", None)
                for box, txt in zip(boxes if boxes is not None else [], getattr(r, "txts", None) or []):
                    xs, ys = [p[0] for p in box], [p[1] for p in box]
                    lines.append({"text": txt, "x": int(min(xs)), "y": int(min(ys)),
                                  "w": int(max(xs) - min(xs)), "h": int(max(ys) - min(ys))})
                return lines
            rows, mask = self._rows(a)
            for y1, y2 in rows:
                cols = np.where(mask[y1:y2].any(axis=0))[0]
                x1, x2 = int(cols.min()), int(cols.max()) + 1
                pad = max(3, (y2 - y1) // 4)
                crop = np.ascontiguousarray(a[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad])
                r = eng(crop, use_det=False, use_cls=False, use_rec=True)
                txt = r.txts[0] if r.txts else ""
                if txt.strip():
                    lines.append({"text": txt, "x": x1, "y": int(y1), "w": x2 - x1, "h": int(y2 - y1)})
                # icon=True: a bright icon left of the text (a skill's) is read as stray letters;
                # also read what follows the last gap within an icon's width of the start
                gaps = [g for g in np.where(np.diff(cols) > max(6, (y2 - y1) // 4))[0]
                        if cols[g] + 1 - x1 <= 2.5 * (y2 - y1)] if icon else []
                if gaps:
                    x3 = int(cols[gaps[-1] + 1])
                    crop = np.ascontiguousarray(a[max(0, y1 - pad):y2 + pad, max(x1, x3 - pad):x2 + pad])
                    r = eng(crop, use_det=False, use_cls=False, use_rec=True)
                    t2 = r.txts[0] if r.txts else ""
                    if t2.strip() and t2 != txt:
                        lines.append({"text": t2, "x": x3, "y": int(y1), "w": x2 - x3, "h": int(y2 - y1)})
            return lines

    def rec(self, a, lang="en"):
        """Read `a` as one line of text, without looking for where the text is first."""
        with self.lock:
            r = self.engine(lang)(np.ascontiguousarray(a), use_det=False, use_cls=False, use_rec=True)
            return r.txts[0] if getattr(r, "txts", None) else ""

    def close(self):
        self.engines.clear()


# Windows built-in OCR --------------------------------------------------------------
WINDOWS_TAGS = {
    "en": "en-US", "ja": "ja", "zh-CN": "zh-Hans-CN", "zh-TW": "zh-Hant-TW", "ko": "ko",
    "fr": "fr-FR", "de": "de-DE", "it": "it-IT", "es": "es-ES", "es-419": "es-MX",
    "pt-BR": "pt-BR", "pl": "pl", "ru": "ru", "th": "th", "ar": "ar",
}


def make(bright=150):
    return RapidOcr(bright=bright)
