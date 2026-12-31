"""On-screen signs of the Night's Tide for the circle timer (nro.timer):

  * the "DAY I / II / III" banner in the middle of the screen: its shape is compared with templates
    (made from 1080p recordings), no text reading. The Chinese game draws it in a font of its own;
  * the message at the right when a circle starts to close: it sits between two thin blue lines,
    at one height for one line of text and a little further apart for two. Only when both lines
    are there is the text read and compared with the game's own two messages.
"""
import difflib
import logging
import re

import numpy as np

from . import paths

log = logging.getLogger(__name__)


class BannerFinder:
    BOX = (715, 500, 1205, 676)  # 1080p box of the banner: always centred, so the days differ in where "DAY" is
    SIZES = (0.98, 1.01, 1.04, 1.07, 1.1, 1.14, 1.18, 1.21)  # it grows while it shows; larger in some versions
    SIZES_ZH = (0.98, 1.0, 1.02)  # the Chinese one hardly grows
    MIN, LEAD = 0.48, 0.04  # real banners score 0.5-0.95, 552 other screens at most 0.25; lead over the other days
    SHIFT = 3  # sideways play, in compared pixels
    PART = 0.5  # compared at half size: plenty for letters 65 px tall

    def __init__(self):
        self._templates = None

    def _load(self):
        import cv2
        self._templates = []
        for day in (1, 2, 3):
            for name, sizes in ((f"day{day}.png", self.SIZES), (f"day{day}_zh.png", self.SIZES_ZH)):
                t = cv2.imread(str(paths.RES / "storm" / name), cv2.IMREAD_GRAYSCALE)
                for k in sizes:
                    self._templates.append((day, cv2.resize(t, None, fx=k * self.PART, fy=k * self.PART,
                                                            interpolation=cv2.INTER_AREA).astype(np.float32)))

    def find(self, img):
        """(day, score) of the banner in `img` (the BOX picture, BGR), else (0, best score)."""
        import cv2
        if self._templates is None:
            self._load()
        w, h = self.BOX[2] - self.BOX[0], self.BOX[3] - self.BOX[1]
        g = img[:, :, :3].min(axis=2)
        if (g > 150).mean() < 0.02:  # the letters are near white
            return 0, 0.0
        g = cv2.resize(g, (round(w * self.PART), round(h * self.PART)), interpolation=cv2.INTER_AREA).astype(np.float32)
        g = np.clip(g - cv2.GaussianBlur(g, (0, 0), 7), 0, 120)  # brighter than what's around
        best = {1: 0.0, 2: 0.0, 3: 0.0}
        for day, t in self._templates:
            r = cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED)
            cx, k = r.shape[1] // 2, self.SHIFT
            best[day] = max(best[day], float(r[:, max(0, cx - k):cx + k + 1].max()))
        first, second = sorted(best.values(), reverse=True)[:2]
        day = max(best, key=best.get)
        return (day if first >= self.MIN and first - second >= self.LEAD else 0), round(first, 2)


class MessageFinder:
    BOX = (1240, 140, 1905, 240)  # 1080p box of the message
    # its frame lines and text rows (1080p y): one line of text, two lines of text
    SHAPES = (((163, 212), ((168, 208),)), ((153, 225), ((150, 188), (187, 224))))
    LINE_MIN = 1.8  # how much bluer a frame line is than the rows around it
    TEXT_MIN = 0.6

    def __init__(self, gd):
        self.texts = {}  # language -> (first message, second message), letters only
        self.gd = gd

    @staticmethod
    def _plain(t):
        return re.sub(r"[\W_]+", "", t).lower()

    def shape(self, img):
        """The text rows of a message frame in `img` (the BOX picture at 1080p), or None."""
        r = img[:, 260:].astype(np.float32)
        p = np.median(r[:, :, 0] - (r[:, :, 1] + r[:, :, 2]) / 2, axis=1)
        d = np.zeros_like(p)
        d[4:-4] = p[4:-4] - (p[:-8] + p[8:]) / 2
        near = lambda y: float(d[y - self.BOX[1] - 3:y - self.BOX[1] + 4].max())
        best = max(self.SHAPES, key=lambda s: min(near(y) for y in s[0]))
        return best[1] if min(near(y) for y in best[0]) >= self.LINE_MIN else None

    def _known(self, lang):
        if lang not in self.texts:
            self.texts[lang] = tuple(self._plain(self.gd.storm_text(i, lang)) for i in (0, 1))
        return self.texts[lang]

    def which(self, img, rows, engine, lang):
        """1 / 2 for the first / second circle's message, 0 for another one."""
        text = "".join(self._plain(engine.rec(img[max(0, a - self.BOX[1]):b - self.BOX[1]], lang)) for a, b in rows)
        score = []
        for known in self._known(lang):
            m = difflib.SequenceMatcher(None, text, known, autojunk=False)
            score.append(sum(b.size for b in m.get_matching_blocks()) / max(1, len(known)))  # scenery adds letters
        hit = int(np.argmax(score))
        log.info("message %r: %s", text, [round(s, 2) for s in score])
        return hit + 1 if score[hit] >= self.TEXT_MIN and score[hit] - score[1 - hit] >= 0.2 else 0
